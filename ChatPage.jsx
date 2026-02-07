import { ChatProvider } from "../contexts/ChatContext";
import Sidebar from "../components/Sidebar";
import ChatWindow from "../components/ChatWindow";

export default function ChatPage() {
  return (
    <ChatProvider>
      <div className="h-screen flex bg-gray-950">
        <Sidebar />
        <ChatWindow />
      </div>
    </ChatProvider>
  );
}
