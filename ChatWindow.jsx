/**
 * ChatWindow Component
 *
 * The main message area. Handles:
 * - Displaying message history with auto-scroll
 * - Infinite scroll to load older messages
 * - Message input with typing indicators
 * - Real-time message updates via WebSocket
 *
 * Concepts:
 * - useRef for DOM manipulation (scroll position)
 * - useEffect for side effects (auto-scroll on new messages)
 * - Debouncing typing events to reduce WebSocket traffic
 */
import { useState, useEffect, useRef, useCallback } from "react";
import { useChat } from "../contexts/ChatContext";
import { useAuth } from "../contexts/AuthContext";
import { format } from "date-fns";
import { Send, ArrowDown, Loader2, MessageSquare } from "lucide-react";
import MessageBubble from "./MessageBubble";
import TypingIndicator from "./TypingIndicator";

export default function ChatWindow() {
  const { activeRoom, messages, sendMessage, sendTyping, typingUsers, loadOlderMessages, loadingMessages, rooms } = useChat();
  const { user } = useAuth();
  const [input, setInput] = useState("");
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const messagesEndRef = useRef(null);
  const messagesContainerRef = useRef(null);
  const typingThrottleRef = useRef(null);
  const isNearBottom = useRef(true);

  const activeRoomData = rooms.find((r) => r.id === activeRoom);

  // Auto-scroll to bottom on new messages (only if user is near bottom)
  useEffect(() => {
    if (isNearBottom.current) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages]);

  // Reset input when switching rooms
  useEffect(() => {
    setInput("");
  }, [activeRoom]);

  const handleScroll = useCallback(() => {
    const container = messagesContainerRef.current;
    if (!container) return;

    const { scrollTop, scrollHeight, clientHeight } = container;
    isNearBottom.current = scrollHeight - scrollTop - clientHeight < 100;
    setShowScrollBtn(!isNearBottom.current);

    // Load older messages when scrolling to top
    if (scrollTop < 50 && !loadingMessages) {
      const prevHeight = scrollHeight;
      loadOlderMessages().then((count) => {
        if (count > 0) {
          // Maintain scroll position after prepending messages
          requestAnimationFrame(() => {
            container.scrollTop = container.scrollHeight - prevHeight;
          });
        }
      });
    }
  }, [loadOlderMessages, loadingMessages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const handleSend = () => {
    if (!input.trim()) return;
    sendMessage(input);
    setInput("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleInputChange = (e) => {
    setInput(e.target.value);
    // Throttle typing events to once per 2 seconds
    if (!typingThrottleRef.current) {
      sendTyping();
      typingThrottleRef.current = setTimeout(() => {
        typingThrottleRef.current = null;
      }, 2000);
    }
  };

  // Group messages by date
  const groupedMessages = messages.reduce((groups, msg) => {
    const date = format(new Date(msg.created_at), "MMMM d, yyyy");
    if (!groups[date]) groups[date] = [];
    groups[date].push(msg);
    return groups;
  }, {});

  const roomTyping = typingUsers[activeRoom];

  if (!activeRoom) {
    return (
      <div className="flex-1 flex items-center justify-center bg-gray-950">
        <div className="text-center text-gray-500">
          <MessageSquare size={48} className="mx-auto mb-3 opacity-30" />
          <p className="text-lg font-medium">Select a conversation</p>
          <p className="text-sm mt-1">Choose from the sidebar or start a new chat</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col bg-gray-950 h-full">
      {/* Chat Header */}
      <div className="px-5 py-3 bg-gray-900 border-b border-gray-800 flex items-center gap-3">
        <div className="w-9 h-9 rounded-full bg-gray-700 flex items-center justify-center text-sm font-bold text-white">
          {activeRoomData?.name?.[0]?.toUpperCase() || "?"}
        </div>
        <div>
          <h2 className="font-semibold text-white text-sm">{activeRoomData?.name || "Chat"}</h2>
          <p className="text-xs text-gray-500">
            {activeRoomData?.members?.length || 0} members
          </p>
        </div>
      </div>

      {/* Messages */}
      <div ref={messagesContainerRef} onScroll={handleScroll}
        className="flex-1 overflow-y-auto px-5 py-4 space-y-1 relative">
        {loadingMessages && messages.length === 0 && (
          <div className="flex justify-center py-4">
            <Loader2 size={24} className="animate-spin text-gray-500" />
          </div>
        )}

        {Object.entries(groupedMessages).map(([date, msgs]) => (
          <div key={date}>
            <div className="flex items-center justify-center my-4">
              <span className="text-xs text-gray-600 bg-gray-900 px-3 py-1 rounded-full">{date}</span>
            </div>
            {msgs.map((msg, i) => {
              const isMine = msg.sender_id === user?.id;
              const showAvatar = i === 0 || msgs[i - 1]?.sender_id !== msg.sender_id;
              return (
                <MessageBubble key={msg.id} message={msg} isMine={isMine} showAvatar={showAvatar} />
              );
            })}
          </div>
        ))}

        {roomTyping && Object.keys(roomTyping).length > 0 && (
          <TypingIndicator users={Object.values(roomTyping)} />
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Scroll to bottom button */}
      {showScrollBtn && (
        <button onClick={scrollToBottom}
          className="absolute bottom-24 right-8 p-2 bg-gray-800 rounded-full shadow-lg hover:bg-gray-700 transition-colors">
          <ArrowDown size={18} className="text-gray-300" />
        </button>
      )}

      {/* Input Area */}
      <div className="px-5 py-3 bg-gray-900 border-t border-gray-800">
        <div className="flex items-end gap-2">
          <textarea
            value={input}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            placeholder="Type a message..."
            rows={1}
            className="flex-1 bg-gray-800 text-white text-sm rounded-xl px-4 py-2.5 outline-none focus:ring-1 focus:ring-indigo-500 placeholder-gray-500 resize-none max-h-32"
            style={{ minHeight: "40px" }}
          />
          <button onClick={handleSend} disabled={!input.trim()}
            className="p-2.5 bg-indigo-600 text-white rounded-xl hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex-shrink-0">
            <Send size={18} />
          </button>
        </div>
      </div>
    </div>
  );
}
