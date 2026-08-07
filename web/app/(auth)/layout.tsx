export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="auth-theme flex min-h-dvh items-center justify-center bg-background px-4 py-12">
      {children}
    </div>
  );
}
