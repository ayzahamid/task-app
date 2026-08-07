import type { NextConfig } from 'next';

const apiOrigin = process.env.API_ORIGIN ?? 'http://localhost:8000';

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Emits a server that carries only the modules it actually reached, so the
  // deployed image holds a fraction of node_modules. On a 512MB instance
  // sharing memory with Python that is the difference between fitting and not.
  output: 'standalone',
  // Keeping the API on the same origin means the session cookie travels with
  // every request and there is no CORS layer to configure.
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${apiOrigin}/api/:path*` }];
  },
};

export default nextConfig;
