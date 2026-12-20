/**
 * Shared quality and indexing guardrails for FreshersBridge job listings.
 * Protects Google AdSense & Search quality by preventing expired, ultra-short,
 * or templated/boilerplate descriptions from being indexed or listed in sitemap.xml.
 */

export const TEMPLATE_JD_PATTERNS: RegExp[] = [
  /work alongside engineering and product teams to build, test, and maintain high-quality software applications/i,
  /assist in collecting, cleaning, and preprocessing structured and/i,
  /contribute to active software engineering tasks, feature implementation/i,
  /great opportunity for .* role at /i,
];

export const MIN_INDEXABLE_DESCRIPTION_LENGTH = 350;
export const MAX_JOB_AGE_DAYS = 60;

export function stripHtmlToPlainText(text?: string | null): string {
  if (!text) return '';
  return text.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
}

export function isTemplateDescription(description?: string | null): boolean {
  const plain = stripHtmlToPlainText(description);
  if (!plain) return true;
  return TEMPLATE_JD_PATTERNS.some((pattern) => pattern.test(plain));
}

export function isExpiredJob(job: {
  application_deadline?: string | null;
  created_at?: string | null;
}): boolean {
  const now = Date.now();
  if (job.application_deadline) {
    const deadlineMs = new Date(job.application_deadline).getTime();
    if (!Number.isNaN(deadlineMs)) {
      return deadlineMs < now;
    }
  }
  if (job.created_at) {
    const createdMs = new Date(job.created_at).getTime();
    if (!Number.isNaN(createdMs)) {
      return now - createdMs > MAX_JOB_AGE_DAYS * 24 * 60 * 60 * 1000;
    }
  }
  return false;
}

export function isThinOrTemplatedJob(job: { description?: string | null }): boolean {
  const plain = stripHtmlToPlainText(job.description);
  if (plain.length < MIN_INDEXABLE_DESCRIPTION_LENGTH) return true;
  return isTemplateDescription(plain);
}

export function isIndexableJob(job: {
  description?: string | null;
  application_deadline?: string | null;
  created_at?: string | null;
}): boolean {
  return !isExpiredJob(job) && !isThinOrTemplatedJob(job);
}
