import { cache } from 'react';
import { supabase } from '@/lib/supabase';
import JobCard from '@/components/JobCard';
import JobFilters from '@/components/JobFilters';
import SearchBar from '@/components/SearchBar';
import Pagination from '@/components/Pagination';
import Link from 'next/link';
import { GraduationCap, Briefcase } from 'lucide-react';
import { Metadata } from 'next';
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

interface InternshipsPageProps {
  searchParams: Promise<SearchParams>;
}

export const dynamic = 'force-dynamic';
export const revalidate = 0;

// Dynamic SEO Metadata for /internships
export async function generateMetadata({ searchParams }: InternshipsPageProps): Promise<Metadata> {
  const resolvedSearchParams = await searchParams;
  const q = (resolvedSearchParams.q || '').trim();
  const location = (resolvedSearchParams.location || '').trim();
  const categorySlug = (resolvedSearchParams.category || '').trim();
  const page = resolvedSearchParams.page || '1';

  const hasFilterParams = Boolean(q || location || resolvedSearchParams.eligibility || resolvedSearchParams.featured || parseInt(page) > 1);

  const categories = await getCachedCategories();
  const activeCat = resolveCategory(categories, categorySlug);

  const baseTitle = activeCat
    ? `${activeCat.name} Internships for Students & Freshers (2026 Batch) | Apply Online - FreshersBridge`
    : 'Browse Latest Tech & Software Internships for College Students 2026 | Apply Online - FreshersBridge';
  const baseDesc = activeCat
    ? `Find verified ${activeCat.name} internship opportunities, summer training roles, and student internships across India on FreshersBridge (2024, 2025, 2026 Batch). Apply online.`
    : 'Apply for verified software engineering internships, developer roles, and tech trainee programs for college students & 2026 batch graduates. Apply online on FreshersBridge.';

  return {
    title: baseTitle,
    description: baseDesc,
    alternates: {
      canonical: activeCat 
        ? `https://freshersbridge.in/internships?category=${activeCat.slug}` 
        : 'https://freshersbridge.in/internships',
    },
    // Protect crawl budget from parameter bloat: noindex query combos while following internal links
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
      url: 'https://freshersbridge.in/internships',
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

export default async function InternshipsPage({ searchParams }: InternshipsPageProps) {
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

  // 2. Pagination parameters (10 internships per page)
  const itemsPerPage = 10;
  const currentPage = parseInt(page) || 1;
  const from = (currentPage - 1) * itemsPerPage;
  const to = from + itemsPerPage - 1;

  // 3. High-performance cached internships query
  const cacheKey = `internships:${q}:${location}:${categoryId}:${eligibility}:${featured}:${page}`;
  const { internships, totalCount } = await fetchWithCache<{ internships: Job[]; totalCount: number }>(
    cacheKey,
    async () => {
      try {
        let queryBuilder = supabase
          .from('jobs')
          .select('id, title, slug, company, location, salary, eligibility, skills, created_at, category_id, featured_job, categories(id, name, slug)', { count: 'exact' });

        if (location) queryBuilder = queryBuilder.ilike('location', `%${location}%`);
        if (categoryId) queryBuilder = queryBuilder.eq('category_id', categoryId);
        if (eligibility) queryBuilder = queryBuilder.ilike('eligibility', `%${eligibility}%`);
        if (featured === 'true') queryBuilder = queryBuilder.eq('featured_job', true);

        // Internships are strictly defined by title (Intern, Internship, Apprentice, Fellowship)
        if (q) {
          queryBuilder = queryBuilder
            .or(`title.ilike.%${q}%,company.ilike.%${q}%,eligibility.ilike.%${q}%`)
            .or('title.ilike.%intern%,title.ilike.%internship%,title.ilike.%apprentice%,title.ilike.%fellowship%');
        } else {
          queryBuilder = queryBuilder.or(
            'title.ilike.%intern%,title.ilike.%internship%,title.ilike.%apprentice%,title.ilike.%fellowship%'
          );
        }

        const { data, count, error } = await queryBuilder
          .order('created_at', { ascending: false })
          .range(from, to);

        if (error) throw error;
        return {
          internships: (data || []) as unknown as Job[],
          totalCount: count || 0,
        };
      } catch (err: any) {
        console.error('Error fetching internships:', err);
        return { internships: [], totalCount: 0 };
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
    return `/internships?${params.toString()}`;
  };

  return (
    <div className="mx-auto max-w-6xl px-4 pt-4 sm:pt-6 pb-16 sm:pb-24 sm:px-6 lg:px-8 w-full space-y-5">
      {/* Header & Search Bar Section */}
      <div className="flex flex-col gap-2 items-center md:items-start">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 dark:bg-emerald-950/40 px-3 py-1 text-xs font-bold text-emerald-700 dark:text-emerald-400">
          <GraduationCap className="h-3.5 w-3.5" />
          Freshers & Student Internship Opportunities
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground tracking-tight">
          Browse Developer & Tech Internships
        </h1>
        <p className="text-xs sm:text-sm text-muted-foreground">
          Showing {totalCount} verified internships for freshers.
        </p>
        <div className="w-full flex justify-start pt-1">
          <SearchBar 
            initialQuery={q} 
            initialLocation={location} 
            buttonText="Search Internships"
            targetPath="/internships"
            placeholder="Role, skills, or tech stack..."
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Filters Sidebar */}
        <aside className="lg:col-span-4 xl:col-span-3 lg:sticky lg:top-24 self-start h-fit space-y-4">
          <JobFilters categories={categories} />
        </aside>

        {/* Internships List Area */}
        <main className="lg:col-span-8 xl:col-span-9 space-y-4">
          {internships.length > 0 ? (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {internships.map((internship) => (
                  <JobCard key={internship.id} job={internship} />
                ))}
              </div>

              {/* Smart Pagination */}
              <Pagination
                currentPage={currentPage}
                totalPages={totalPages}
                totalCount={totalCount}
                from={from}
                to={to}
                itemLabel="internships"
                baseUrl={getPaginationUrl}
              />
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-border p-12 text-center space-y-3 bg-card">
              <Briefcase className="mx-auto h-12 w-12 text-muted-foreground/50" />
              <h3 className="text-lg font-bold text-foreground">No internships found</h3>
              <p className="text-sm text-muted-foreground max-w-sm mx-auto">
                We couldn&apos;t find any internship openings matching your criteria. Try adjusting your search filters or browse other categories.
              </p>
              <Link
                href="/internships"
                prefetch={false}
                className="inline-flex items-center justify-center rounded-lg bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-500 transition-all"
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
