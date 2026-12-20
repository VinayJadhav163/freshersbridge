import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false,
  compress: true,
  poweredByHeader: false,
  reactStrictMode: true,
  experimental: {
    optimizePackageImports: [
      'lucide-react',
      'clsx',
      'tailwind-merge',
      'framer-motion',
      'motion',
    ],
  },
  images: {
    unoptimized: true,
    formats: ['image/avif', 'image/webp'],
    minimumCacheTTL: 60 * 60 * 24 * 7, // 7 days
  },
  async redirects() {
    return [
      {
        source: '/guides/data-analyst-interview-questions-answers-freshers',
        destination: '/guides/data-analyst-roadmap-fresher-jobs-salary-interview-guide-2026',
        permanent: true,
      },
      {
        source: '/guides/full-stack-developer-roadmap-freshers-guide',
        destination: '/guides/full-stack-web-development-roadmap-college-students',
        permanent: true,
      },
    ];
  },
  async headers() {
    return [
      {
        source: '/(.*)',
        headers: [
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff',
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin',
          },
          {
            key: 'Strict-Transport-Security',
            value: 'max-age=31536000; includeSubDomains',
          },
          {
            key: 'X-XSS-Protection',
            value: '1; mode=block',
          },
        ],
      },
      {
        // Cache public pages at the CDN edge to protect free-tier compute limits
        source: '/(jobs|internships|guides|companies|career-tools|about|contact|privacy-policy|terms|disclaimer|affiliate-disclosure)/:path*',
        headers: [
          {
            key: 'Cache-Control',
            value: 'public, max-age=0, s-maxage=3600, stale-while-revalidate=86400',
          },
        ],
      },
      {
        source: '/(jobs|internships)',
        headers: [
          {
            key: 'Cache-Control',
            value: 'public, max-age=0, s-maxage=600, stale-while-revalidate=3600',
          },
        ],
      },
      {
        // Aggressive caching for static assets & immutable media (CSS, JS, Fonts, Icons)
        source: '/:all*(svg|jpg|png|webp|avif|ico|woff|woff2|ttf|otf)',
        headers: [
          {
            key: 'Cache-Control',
            value: 'public, max-age=31536000, immutable',
          },
        ],
      },
    ];
  },
};

export default nextConfig;

