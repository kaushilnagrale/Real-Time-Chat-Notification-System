import { format } from "date-fns";
import { Check, CheckCheck } from "lucide-react";

export default function MessageBubble({ message, isMine, showAvatar }) {
  const time = format(new Date(message.created_at), "h:mm a");

  return (
    <div className={`flex gap-2 animate-fade-in ${isMine ? "flex-row-reverse" : ""} ${showAvatar ? "mt-3" : "mt-0.5"}`}>
      {/* Avatar */}
      <div className="w-8 flex-shrink-0">
        {showAvatar && !isMine && (
          <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center text-xs font-bold text-white">
            {message.sender_username?.[0]?.toUpperCase()}
          </div>
        )}
      </div>

      {/* Message */}
      <div className={`max-w-[65%] ${isMine ? "items-end" : "items-start"}`}>
        {showAvatar && !isMine && (
          <p className="text-xs text-gray-500 mb-0.5 ml-1">{message.sender_username}</p>
        )}
        <div className={`px-3.5 py-2 rounded-2xl text-sm leading-relaxed ${
          isMine
            ? "bg-indigo-600 text-white rounded-br-md"
            : "bg-gray-800 text-gray-100 rounded-bl-md"
        }`}>
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
          <div className={`flex items-center gap-1 mt-0.5 ${isMine ? "justify-end" : ""}`}>
            <span className="text-[10px] opacity-60">{time}</span>
            {isMine && (
              message.read_by?.length > 1
                ? <CheckCheck size={12} className="text-blue-300" />
                : <Check size={12} className="opacity-60" />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
