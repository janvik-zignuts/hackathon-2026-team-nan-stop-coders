import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,

  images: {
    // Add the hosts that next/image may load from:
    // { protocol: "https", hostname: "cdn.example.com" },
    remotePatterns: [],
  },

  // Forward API calls to the backend, so CORS is not needed.
  async rewrites() {
    const apiOrigin = process.env.API_ORIGIN;
    if (!apiOrigin) return [];
    return [{ source: '/api/v1/:path*', destination: `${apiOrigin}/api/v1/:path*` }];
  },
};

export default nextConfig;
