import { useState } from "react";
import { useChat } from "../contexts/ChatContext";
import { useAuth } from "../contexts/AuthContext";
import { X, Search, UserPlus, Users } from "lucide-react";

export default function NewChatModal({ onClose }) {
  const { users, onlineUsers, createRoom, selectRoom } = useChat();
  const { user } = useAuth();
  const [searchQuery, setSearchQuery] = useState("");
  const [tab, setTab] = useState("direct"); // direct | group
  const [selectedMembers, setSelectedMembers] = useState([]);
  const [groupName, setGroupName] = useState("");

  const filteredUsers = users.filter(
    (u) => u.id !== user?.id && u.username.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleDirectChat = async (targetUser) => {
    try {
      const room = await createRoom([targetUser.id], null, "direct");
      selectRoom(room.id);
      onClose();
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateGroup = async () => {
    if (selectedMembers.length < 2 || !groupName.trim()) return;
    try {
      const room = await createRoom(selectedMembers, groupName.trim(), "group");
      selectRoom(room.id);
      onClose();
    } catch (err) {
      console.error(err);
    }
  };

  const toggleMember = (userId) => {
    setSelectedMembers((prev) =>
      prev.includes(userId) ? prev.filter((id) => id !== userId) : [...prev, userId]
    );
  };

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={onClose}>
      <div className="bg-gray-900 rounded-xl w-96 max-h-[80vh] flex flex-col border border-gray-700"
        onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="p-4 border-b border-gray-800 flex justify-between items-center">
          <h2 className="font-semibold text-white">New Conversation</h2>
          <button onClick={onClose} className="p-1 hover:bg-gray-800 rounded"><X size={18} className="text-gray-400" /></button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-gray-800">
          <button onClick={() => setTab("direct")}
            className={`flex-1 py-2 text-sm font-medium flex items-center justify-center gap-1 ${
              tab === "direct" ? "text-indigo-400 border-b-2 border-indigo-400" : "text-gray-500"}`}>
            <UserPlus size={14} /> Direct Message
          </button>
          <button onClick={() => setTab("group")}
            className={`flex-1 py-2 text-sm font-medium flex items-center justify-center gap-1 ${
              tab === "group" ? "text-indigo-400 border-b-2 border-indigo-400" : "text-gray-500"}`}>
            <Users size={14} /> Group Chat
          </button>
        </div>

        {/* Search */}
        <div className="p-3">
          <div className="relative">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
            <input type="text" placeholder="Search users..." value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-gray-800 text-sm text-white rounded-lg pl-9 pr-3 py-2 outline-none focus:ring-1 focus:ring-indigo-500 placeholder-gray-500" />
          </div>
        </div>

        {/* Group name input */}
        {tab === "group" && (
          <div className="px-3 pb-2">
            <input type="text" placeholder="Group name..." value={groupName}
              onChange={(e) => setGroupName(e.target.value)}
              className="w-full bg-gray-800 text-sm text-white rounded-lg px-3 py-2 outline-none focus:ring-1 focus:ring-indigo-500 placeholder-gray-500" />
            {selectedMembers.length > 0 && (
              <p className="text-xs text-gray-500 mt-1">{selectedMembers.length} members selected</p>
            )}
          </div>
        )}

        {/* User List */}
        <div className="flex-1 overflow-y-auto px-1">
          {filteredUsers.map((u) => (
            <button key={u.id}
              onClick={() => tab === "direct" ? handleDirectChat(u) : toggleMember(u.id)}
              className={`w-full p-3 flex items-center gap-3 hover:bg-gray-800 rounded-lg transition-colors ${
                tab === "group" && selectedMembers.includes(u.id) ? "bg-gray-800" : ""}`}>
              <div className="relative">
                <div className="w-9 h-9 rounded-full flex items-center justify-center text-sm font-bold"
                  style={{ backgroundColor: u.avatar_color }}>
                  {u.username[0].toUpperCase()}
                </div>
                <span className={`absolute bottom-0 right-0 w-2.5 h-2.5 rounded-full border-2 border-gray-900 ${
                  onlineUsers.has(u.id) ? "bg-green-500" : "bg-gray-600"}`} />
              </div>
              <div className="flex-1 text-left">
                <p className="text-sm font-medium text-white">{u.username}</p>
                <p className="text-xs text-gray-500">{onlineUsers.has(u.id) ? "Online" : "Offline"}</p>
              </div>
              {tab === "group" && (
                <div className={`w-5 h-5 rounded border-2 flex items-center justify-center ${
                  selectedMembers.includes(u.id) ? "bg-indigo-500 border-indigo-500" : "border-gray-600"}`}>
                  {selectedMembers.includes(u.id) && <span className="text-white text-xs">✓</span>}
                </div>
              )}
            </button>
          ))}
        </div>

        {/* Create Group Button */}
        {tab === "group" && (
          <div className="p-3 border-t border-gray-800">
            <button onClick={handleCreateGroup}
              disabled={selectedMembers.length < 2 || !groupName.trim()}
              className="w-full py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors">
              Create Group ({selectedMembers.length} members)
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
