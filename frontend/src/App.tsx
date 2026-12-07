import { AdminPage } from '@/components/admin/AdminPage'
import { ChatPage } from '@/components/chat/ChatPage'

// Two pages do not need a router library (decided in #17): a full page load per switch.
export default function App() {
  return window.location.pathname.startsWith('/admin') ? <AdminPage /> : <ChatPage />
}
