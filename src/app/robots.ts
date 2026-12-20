import { MetadataRoute } from 'next';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: '*',
        allow: '/',
        disallow: [
          '/nandini',
          '/admin',
          '/api/',
          '/*?*q=',
          '/*?*location=',
          '/*?*eligibility=',
          '/*?*featured=',
          '/*?*from=',
        ],
      },
      // Allow search & Google crawlers on canonical content while protecting filtered query URLs
      {
        userAgent: ['Googlebot', 'Bingbot', 'Google-Extended'],
        allow: [
          '/',
          '/jobs',
          '/jobs/*',
          '/internships',
          '/internships/*',
          '/companies',
          '/companies/*',
          '/guides',
          '/guides/*',
          '/career-tools',
        ],
        disallow: [
          '/nandini',
          '/admin',
          '/api/',
          '/*?*q=',
          '/*?*location=',
          '/*?*eligibility=',
          '/*?*featured=',
          '/*?*from=',
        ],
      },
      // Block high-volume non-revenue scrapers & aggressive AI crawlers from exhausting free hosting limits
      {
        userAgent: [
          'GPTBot',
          'ChatGPT-User',
          'ClaudeBot',
          'PerplexityBot',
          'Bytespider',
          'CCBot',
          'Amazonbot',
        ],
        disallow: '/',
      },
    ],
    sitemap: 'https://freshersbridge.in/sitemap.xml',
  };
}

