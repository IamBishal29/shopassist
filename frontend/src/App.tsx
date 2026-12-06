import { Button } from '@/components/ui/button'

export default function App() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center gap-4 p-4">
      <h1 className="text-3xl font-semibold">ShopAssist</h1>
      <p className="text-muted-foreground text-center">
        Ask about our policies or your order. The chat arrives in M4.
      </p>
      <Button disabled>Start chat</Button>
    </main>
  )
}
