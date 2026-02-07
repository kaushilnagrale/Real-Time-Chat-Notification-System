export default function TypingIndicator({ users }) {
  if (!users || users.length === 0) return null;

  const text = users.length === 1
    ? `${users[0]} is typing`
    : users.length === 2
    ? `${users[0]} and ${users[1]} are typing`
    : `${users[0]} and ${users.length - 1} others are typing`;

  return (
    <div className="flex items-center gap-2 py-1 animate-fade-in">
      <div className="flex items-center gap-2 bg-gray-800 rounded-2xl rounded-bl-md px-4 py-2.5 ml-10">
        <div className="flex gap-1">
          <span className="typing-dot w-1.5 h-1.5 bg-gray-400 rounded-full" />
          <span className="typing-dot w-1.5 h-1.5 bg-gray-400 rounded-full" />
          <span className="typing-dot w-1.5 h-1.5 bg-gray-400 rounded-full" />
        </div>
        <span className="text-xs text-gray-500">{text}</span>
      </div>
    </div>
  );
}
