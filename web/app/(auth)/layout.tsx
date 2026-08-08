export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="h-full overflow-y-auto bg-background">
      <div className="flex min-h-full items-center justify-center px-4 py-12">
        {children}
      </div>
    </div>
  );
}
