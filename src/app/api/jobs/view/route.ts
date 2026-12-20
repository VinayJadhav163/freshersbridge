import { NextRequest, NextResponse } from 'next/server';
import { supabase } from '@/lib/supabase';

export async function POST(req: NextRequest) {
  try {
    const { jobId } = await req.json();
    if (!jobId) {
      return NextResponse.json({ success: false, error: 'Missing jobId' }, { status: 400 });
    }

    // Increment views_count safely in Supabase
    const { data: job } = await supabase
      .from('jobs')
      .select('views_count')
      .eq('id', jobId)
      .single();

    if (job) {
      const nextViews = (job.views_count || 0) + 1;
      await supabase
        .from('jobs')
        .update({ views_count: nextViews })
        .eq('id', jobId);
    }

    return NextResponse.json({ success: true });
  } catch (err: any) {
    return NextResponse.json({ success: false, error: err?.message }, { status: 500 });
  }
}
