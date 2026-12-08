import Button from '../components/Button'

export default function NotFound() {
  return (
    <main className="grid min-h-screen place-items-center bg-paper px-5 text-center">
      <div>
        <h1 className="text-5xl font-semibold">Page not found</h1>
        <p className="mt-3 text-muted">The page you’re looking for doesn’t exist or has moved.</p>
        <Button to="/" className="mt-6">Back to home</Button>
      </div>
    </main>
  )
}
