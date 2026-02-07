/**
 * Chat Context — Central state management for all chat data.
 *
 * Manages: rooms list, active room, messages, typing indicators,
 * online presence, and WebSocket event subscriptions.
 */
import { createContext, useContext, useState, useEffect, useCallback, useRef } from "react";
import { chatAPI } from "../services/api";
import wsService from "../services/websocket";
import { useAuth } from "./AuthContext";

const ChatContext = createContext(null);

export function ChatProvider({ children }) {
  const { user } = useAuth();
  const [rooms, setRooms] = useState([]);
  const [activeRoom, setActiveRoom] = useState(null);
  const [messages, setMessages] = useState([]);
  const [typingUsers, setTypingUsers] = useState({});
  const [onlineUsers, setOnlineUsers] = useState(new Set());
  const [users, setUsers] = useState([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const typingTimeouts = useRef({});

  // Load rooms on mount
  useEffect(() => {
    if (user) {
      loadRooms();
      loadUsers();
    }
  }, [user]);

  // Subscribe to WebSocket events
  useEffect(() => {
    if (!user) return;

    const unsubs = [
      wsService.on("new_message", handleNewMessage),
      wsService.on("typing", handleTypingEvent),
      wsService.on("presence", handlePresenceEvent),
      wsService.on("read_receipt", handleReadReceipt),
    ];

    return () => unsubs.forEach((unsub) => unsub());
  }, [user, activeRoom]);

  const loadRooms = async () => {
    try {
      const { data } = await chatAPI.getRooms();
      setRooms(data);
    } catch (err) {
      console.error("Failed to load rooms:", err);
    }
  };

  const loadUsers = async () => {
    try {
      const { data } = await chatAPI.getUsers();
      setUsers(data);
      setOnlineUsers(new Set(data.filter((u) => u.is_online).map((u) => u.id)));
    } catch (err) {
      console.error("Failed to load users:", err);
    }
  };

  const selectRoom = useCallback(async (roomId) => {
    if (activeRoom) {
      wsService.send("leave_room", { room_id: activeRoom });
    }

    setActiveRoom(roomId);
    setMessages([]);
    setLoadingMessages(true);

    try {
      const { data } = await chatAPI.getMessages(roomId);
      setMessages(data);
      wsService.send("join_room", { room_id: roomId });

      // Mark messages as read
      const unreadIds = data
        .filter((m) => m.sender_id !== user.id && !m.read_by?.includes(user.id))
        .map((m) => m.id);
      if (unreadIds.length > 0) {
        wsService.send("read_receipt", { room_id: roomId, message_ids: unreadIds });
      }
    } catch (err) {
      console.error("Failed to load messages:", err);
    } finally {
      setLoadingMessages(false);
    }
  }, [activeRoom, user]);

  const sendMessage = useCallback((content) => {
    if (!activeRoom || !content.trim()) return;
    wsService.send("chat_message", {
      room_id: activeRoom,
      content: content.trim(),
    });
  }, [activeRoom]);

  const sendTyping = useCallback(() => {
    if (!activeRoom) return;
    wsService.send("typing", { room_id: activeRoom });
  }, [activeRoom]);

  const createRoom = useCallback(async (memberIds, name, type = "direct") => {
    try {
      const { data } = await chatAPI.createRoom({
        members: memberIds,
        name,
        room_type: type,
      });
      await loadRooms();
      return data;
    } catch (err) {
      console.error("Failed to create room:", err);
      throw err;
    }
  }, []);

  // ─── WebSocket Event Handlers ─────────────────────────────

  const handleNewMessage = useCallback((data) => {
    const msg = data.message;

    // Add to messages if in the active room
    setMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev;
      if (msg.room_id === activeRoom) return [...prev, msg];
      return prev;
    });

    // Update room's last message
    setRooms((prev) =>
      prev.map((room) =>
        room.id === msg.room_id
          ? {
              ...room,
              last_message: msg,
              unread_count:
                msg.room_id !== activeRoom && msg.sender_id !== user?.id
                  ? (room.unread_count || 0) + 1
                  : room.unread_count,
            }
          : room
      )
    );

    // Clear typing indicator for sender
    setTypingUsers((prev) => {
      const updated = { ...prev };
      if (updated[msg.room_id]) {
        delete updated[msg.room_id][msg.sender_id];
        if (Object.keys(updated[msg.room_id]).length === 0) {
          delete updated[msg.room_id];
        }
      }
      return updated;
    });
  }, [activeRoom, user]);

  const handleTypingEvent = useCallback((data) => {
    const { room_id, user_id, username } = data;
    if (user_id === user?.id) return;

    setTypingUsers((prev) => ({
      ...prev,
      [room_id]: { ...prev[room_id], [user_id]: username },
    }));

    // Clear after 3 seconds
    const key = `${room_id}:${user_id}`;
    if (typingTimeouts.current[key]) clearTimeout(typingTimeouts.current[key]);
    typingTimeouts.current[key] = setTimeout(() => {
      setTypingUsers((prev) => {
        const updated = { ...prev };
        if (updated[room_id]) {
          delete updated[room_id][user_id];
          if (Object.keys(updated[room_id]).length === 0) delete updated[room_id];
        }
        return updated;
      });
    }, 3000);
  }, [user]);

  const handlePresenceEvent = useCallback((data) => {
    setOnlineUsers((prev) => {
      const updated = new Set(prev);
      if (data.is_online) updated.add(data.user_id);
      else updated.delete(data.user_id);
      return updated;
    });
  }, []);

  const handleReadReceipt = useCallback((data) => {
    setMessages((prev) =>
      prev.map((msg) =>
        data.message_ids.includes(msg.id)
          ? { ...msg, read_by: [...(msg.read_by || []), data.user_id] }
          : msg
      )
    );
  }, []);

  const loadOlderMessages = useCallback(async () => {
    if (!activeRoom || messages.length === 0 || loadingMessages) return;
    setLoadingMessages(true);
    try {
      const { data } = await chatAPI.getMessages(activeRoom, messages[0].created_at);
      if (data.length > 0) {
        setMessages((prev) => [...data, ...prev]);
      }
      return data.length;
    } catch (err) {
      console.error("Failed to load older messages:", err);
      return 0;
    } finally {
      setLoadingMessages(false);
    }
  }, [activeRoom, messages, loadingMessages]);

  return (
    <ChatContext.Provider
      value={{
        rooms, activeRoom, messages, typingUsers, onlineUsers, users,
        loadingMessages, selectRoom, sendMessage, sendTyping,
        createRoom, loadOlderMessages, loadRooms,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export const useChat = () => {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error("useChat must be used within ChatProvider");
  return ctx;
};
