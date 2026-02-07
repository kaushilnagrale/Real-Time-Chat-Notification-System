import { useState } from "react";
import { useChat } from "../contexts/ChatContext";
import { useAuth } from "../contexts/AuthContext";
import { formatDistanceToNow } from "date-fns";
import { MessageSquare, Plus, Users, LogOut, Search, X } from "lucide-react";
import NewChatModal from "./NewChatModal";

export default function Sidebar() {
  const { rooms, activeRoom, selectRoom, onlineUsers, typingUsers } = useChat();
  const { user, logout } = useAuth();
  const [showNewChat, setShowNewChat] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const filteredRooms = rooms.filter((room) =>
    room.name?.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="w-80 bg-gray-900 text-white flex flex-col h-full border-r border-gray-800">
      <div className="p-4 border-b border-gray-800">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold"
              style={{ backgroundColor: user?.avatar_color }}>
              {user?.username?.[0]?.toUpperCase()}
            </div>
            <span className="font-semibold">{user?.username}</span>
          </div>
          <div className="flex gap-1">
            <button onClick={() => setShowNewChat(true)}
              className="p-2 hover:bg-gray-800 rounded-lg transition-colors" title="New Chat">
              <Plus size={18} />
            </button>
            <button onClick={logout}
              className="p-2 hover:bg-gray-800 rounded-lg transition-colors text-gray-400" title="Logout">
              <LogOut size={18} />
            </button>
          </div>
        </div>
        <div className="relative">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input type="text" placeholder="Search conversations..."
            value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-gray-800 text-sm rounded-lg pl-9 pr-8 py-2 outline-none focus:ring-1 focus:ring-indigo-500 placeholder-gray-500" />
          {searchQuery && (
            <button onClick={() => setSearchQuery("")} className="absolute right-2 top-1/2 -translate-y-1/2">
              <X size={14} className="text-gray-500" />
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        {filteredRooms.length === 0 ? (
          <div className="text-center text-gray-500 mt-8 px-4">
            <MessageSquare size={32} className="mx-auto mb-2 opacity-50" />
            <p className="text-sm">No conversations yet</p>
            <button onClick={() => setShowNewChat(true)} className="text-indigo-400 text-sm mt-1 hover:underline">
              Start a new chat
            </button>
          </div>
        ) : (
          filteredRooms.map((room) => (
            <button key={room.id} onClick={() => selectRoom(room.id)}
              className={`w-full p-3 flex items-center gap-3 hover:bg-gray-800 transition-colors border-l-2 ${
                activeRoom === room.id ? "bg-gray-800 border-indigo-500" : "border-transparent"}`}>
              <div className="relative flex-shrink-0">
                <div className="w-10 h-10 rounded-full bg-gray-700 flex items-center justify-center">
                  {room.room_type === "group" ? (
                    <Users size={18} className="text-gray-400" />
                  ) : (
                    <span className="text-sm font-bold">{room.name?.[0]?.toUpperCase() || "?"}</span>
                  )}
                </div>
                {room.room_type === "direct" && (() => {
                  const otherId = room.members?.find((id) => id !== user?.id);
                  const isOnline = otherId && onlineUsers.has(otherId);
                  return (
                    <span className={`absolute bottom-0 right-0 w-3 h-3 rounded-full border-2 border-gray-900 ${
                      isOnline ? "bg-green-500" : "bg-gray-600"}`} />
                  );
                })()}
              </div>
              <div className="flex-1 min-w-0 text-left">
                <div className="flex justify-between items-baseline">
                  <span className="font-medium text-sm truncate">{room.name || "Chat"}</span>
                  {room.last_message && (
                    <span className="text-xs text-gray-500 flex-shrink-0 ml-2">
                      {formatDistanceToNow(new Date(room.last_message.created_at), { addSuffix: false })}
                    </span>
                  )}
                </div>
                <div className="flex justify-between items-center">
                  <p className="text-xs text-gray-400 truncate">
                    {typingUsers[room.id]
                      ? Object.values(typingUsers[room.id]).join(", ") + " typing..."
                      : room.last_message
                      ? room.last_message.sender_username + ": " + room.last_message.content
                      : "No messages yet"}
                  </p>
                  {room.unread_count > 0 && (
                    <span className="bg-indigo-500 text-white text-xs rounded-full px-1.5 py-0.5 min-w-[20px] text-center flex-shrink-0 ml-2">
                      {room.unread_count}
                    </span>
                  )}
                </div>
              </div>
            </button>
          ))
        )}
      </div>
      {showNewChat && <NewChatModal onClose={() => setShowNewChat(false)} />}
    </div>
  );
}
