import { Metadata } from 'next';
import { cache } from 'react';
import { supabase } from '@/lib/supabase';
import JobCard from '@/components/JobCard';
import JobFilters from '@/components/JobFilters';
import SearchBar from '@/components/SearchBar';
import Pagination from '@/components/Pagination';
import Link from 'next/link';
import { Briefcase } from 'lucide-react';
import { Job, Category } from '@/types';
import { resolveCategory, sortCategories } from '@/lib/categoryResolver';
import { fetchWithCache } from '@/lib/dataCache';

interface SearchParams {
  q?: string;
  location?: string;
  category?: string;
  eligibility?: string;
  featured?: string;
  page?: string;
}

interface JobsPageProps {
  searchParams: Promise<SearchParams>;
}

export const dynamic = 'force-dynamic';
export const revalidate = 0;

// Dynamic SEO Metadata for /jobs
export async function generateMetadata({ searchParams }: JobsPageProps): Promise<Metadata> {
  const resolvedSearchParams = await searchParams;
  const q = (resolvedSearchParams.q || '').trim();
  const location = (resolvedSearchParams.location || '').trim();
  const categorySlug = (resolvedSearchParams.category || '').trim();
  const page = resolvedSearchParams.page || '1';

  const hasFilterParams = Boolean(q || location || resolvedSearchParams.eligibility || resolvedSearchParams.featured || parseInt(page) > 1);

  const categories = await getCachedCategories();
  const activeCat = resolveCategory(categories, categorySlug);

  const baseTitle = activeCat
    ? `${activeCat.name} Jobs for Freshers (2026 Batch) | Apply Online - FreshersBridge`
    : 'Browse Latest Off-Campus Tech Jobs for Freshers 2026 | Apply Online - FreshersBridge';
  const baseDesc = activeCat
    ? `Explore verified ${activeCat.name} entry-level job openings, graduate drives, and fresher engineering roles across India on FreshersBridge (2024, 2025, 2026 Batch). Apply online.`
    : 'Explore verified entry-level software developer jobs, IT openings, and off-campus drives for college freshers across top tech companies in India (2026 Batch). Apply online.';

  return {
    title: baseTitle,
    description: baseDesc,
    alternates: {
      canonical: activeCat 
        ? `https://freshersbridge.in/jobs?category=${activeCat.slug}` 
        : 'https://freshersbridge.in/jobs',
    },
    // Protect crawl budget from parameter bloat: noindex search query combinations while following internal links
    robots: hasFilterParams
      ? {
          index: false,
          follow: true,
        }
      : {
          index: true,
          follow: true,
        },
    openGraph: {
      title: baseTitle,
      description: baseDesc,
      url: 'https://freshersbridge.in/jobs',
      type: 'website',
    },
  };
}

// Cached category lookup with strict sorting
const getCachedCategories = cache(async (): Promise<Category[]> => {
  return fetchWithCache<Category[]>('all_categories', async () => {
    const { data } = await supabase.from('categories').select('*');
    return sortCategories((data || []) as Category[]);
  }, 300);
});

export default async function JobsPage({ searchParams }: JobsPageProps) {
  const resolvedSearchParams = await searchParams;
  const q = (resolvedSearchParams.q || '').trim();
  const location = (resolvedSearchParams.location || '').trim();
  const categorySlug = (resolvedSearchParams.category || '').trim();
  const eligibility = (resolvedSearchParams.eligibility || '').trim();
  const featured = (resolvedSearchParams.featured || '').trim();
  const page = resolvedSearchParams.page || '1';

  // 1. Fetch cached categories and resolve active category
  const categories = await getCachedCategories();
  const activeCat = resolveCategory(categories, categorySlug);
  const categoryId = activeCat?.id || '';

  // 2. Pagination indices (10 jobs per page)
  const itemsPerPage = 10;
  const currentPage = parseInt(page) || 1;
  const from = (currentPage - 1) * itemsPerPage;
  const to = from + itemsPerPage - 1;

  // 3. High-speed cached query execution
  const cacheKey = `jobs:${q}:${location}:${categoryId}:${eligibility}:${featured}:${page}`;
  const { jobs, totalCount } = await fetchWithCache<{ jobs: Job[]; totalCount: number }>(
    cacheKey,
    async () => {
      let queryBuilder = supabase
        .from('jobs')
        .select('id, title, slug, company, location, salary, eligibility, skills, created_at, category_id, featured_job, apply_url, source_url, categories(id, name, slug)', { count: 'exact' })
        .not('title', 'ilike', '%intern%')
        .not('title', 'ilike', '%internship%')
        .not('title', 'ilike', '%apprentice%')
        .not('title', 'ilike', '%fellowship%')
        .not('apply_url', 'ilike', '%/internship/%');

      if (q) {
        queryBuilder = queryBuilder.or(`title.ilike.%${q}%,company.ilike.%${q}%,eligibility.ilike.%${q}%`);
      }
      if (location) {
        queryBuilder = queryBuilder.ilike('location', `%${location}%`);
      }
      if (categoryId) {
        queryBuilder = queryBuilder.eq('category_id', categoryId);
      }
      if (eligibility) {
        queryBuilder = queryBuilder.ilike('eligibility', `%${eligibility}%`);
      }
      if (featured === 'true') {
        queryBuilder = queryBuilder.eq('featured_job', true);
      }

      try {
        const { data, count, error } = await queryBuilder
          .order('created_at', { ascending: false })
          .range(from, to);

        if (error) throw error;
        // In-memory safety filter to ensure no internship ever slips through
        const cleanJobs = (data || []).filter((j: any) => {
          const t = (j.title || '').toLowerCase();
          const u = (j.apply_url || '').toLowerCase();
          const el = (j.eligibility || '').toLowerCase();
          return !t.includes('intern') && !u.includes('/internship/') && !el.includes('(internship)');
        });

        return {
          jobs: cleanJobs as unknown as Job[],
          totalCount: count || 0,
        };
      } catch (err) {
        console.error('Error fetching jobs:', err);
        return { jobs: [], totalCount: 0 };
      }
    },
    10
  );

  const totalPages = Math.ceil(totalCount / itemsPerPage);

  const getPaginationUrl = (pageNumber: number) => {
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (location) params.set('location', location);
    if (activeCat) params.set('category', activeCat.slug);
    if (eligibility) params.set('eligibility', eligibility);
    if (featured) params.set('featured', featured);
    params.set('page', pageNumber.toString());
    return `/jobs?${params.toString()}`;
  };

  return (
    <div className="mx-auto max-w-6xl px-4 pt-4 sm:pt-6 pb-16 sm:pb-24 sm:px-6 lg:px-8 w-full space-y-5">
      {/* Search Bar Section */}
      <div className="flex flex-col gap-2 items-center md:items-start">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground tracking-tight">
          Browse Freshers Jobs
        </h1>
        <p className="text-xs sm:text-sm text-muted-foreground">
          Showing {totalCount} handpicked full-time job opportunities.
        </p>
        <div className="w-full flex justify-start pt-1">
          <SearchBar initialQuery={q} initialLocation={location} />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Filters Sidebar (Sticky on Scroll) */}
        <aside className="lg:col-span-4 xl:col-span-3 lg:sticky lg:top-24 self-start h-fit space-y-4">
          <JobFilters categories={categories} />
        </aside>

        {/* Jobs List Area */}
        <main className="lg:col-span-8 xl:col-span-9 space-y-4">
          {jobs.length > 0 ? (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {jobs.map((job) => (
                  <JobCard key={job.id} job={job} />
                ))}
              </div>

              {/* Smart Pagination */}
              <Pagination
                currentPage={currentPage}
                totalPages={totalPages}
                totalCount={totalCount}
                from={from}
                to={to}
                itemLabel="jobs"
                baseUrl={getPaginationUrl}
              />
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-border p-12 text-center space-y-3 bg-card">
              <Briefcase className="mx-auto h-12 w-12 text-muted-foreground/50" />
              <h3 className="text-lg font-bold text-foreground">No jobs found</h3>
              <p className="text-sm text-muted-foreground max-w-sm mx-auto">
                We couldn&apos;t find any job openings matching your criteria. Try adjusting your search filters or browse other categories.
              </p>
              <Link
                href="/jobs"
                prefetch={false}
                className="inline-flex items-center justify-center rounded-lg bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-500 transition-all"
              >
                Reset Filters
              </Link>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
