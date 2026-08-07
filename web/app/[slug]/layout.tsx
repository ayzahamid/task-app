export default function OrgLayout({ children }: { children: React.ReactNode }) {
  // Inside the product it is dark. The sign in screens are not.
  return <div className="dark min-h-dvh bg-background text-foreground">{children}</div>;
}
