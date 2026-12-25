import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // RouteGuard holds protected pages back until access is confirmed, so the dev-only instant navigation check
  // would warn on every one of them. A page can still opt in with `export const instant = true`.
  experimental: { instantInsights: { validationLevel: 'manual-warning' } },

  images: {
    // Add the hosts that next/image may load from:
    // { protocol: "https", hostname: "cdn.example.com" },
    remotePatterns: [],
  },

  // Forward API calls to the backend, so CORS is not needed.
  async rewrites() {
    // The paths already start with /api/v1, so a trailing slash or /api in the address is removed.
    const apiOrigin = process.env.NEXT_PUBLIC_BACKEND_BASE_URL?.replace(/\/+$/, '').replace(/\/api(\/v1)?$/, '');
    if (!apiOrigin) return [];
    return [{ source: '/api/v1/:path*', destination: `${apiOrigin}/api/v1/:path*` }];
  },

  // Baseline hardening. No Content-Security-Policy yet: it needs auditing against every
  // script/style/image source this app actually loads before it can be added safely.
  // Permissions-Policy leaves out camera/microphone: the invite flow's planned AI interview needs them.
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Permissions-Policy', value: 'geolocation=()' },
          { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains' },
        ],
      },
    ];
  },
};

export default nextConfig;
