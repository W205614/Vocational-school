import { computed, ref } from 'vue';
import { get } from './client';
import type { Discussion } from './classroom';

export function useClassroomDiscussion(signal: AbortSignal) {
  const posts = ref<Discussion[]>([]);
  const before = ref<string>();
  const questions = computed(() => {
    // The API pages individual posts newest first. Replies can precede their question by several pages.
    const answers = new Map<string, Discussion[]>();
    for (const post of posts.value) {
      if (!post.parentId) continue;
      const key = String(post.parentId);
      if (!answers.has(key)) answers.set(key, []);
      answers.get(key)!.push(post);
    }
    return posts.value.filter((post) => !post.parentId).map((post) => ({
      ...post, replies: (answers.get(String(post.id)) || []).reverse(),
    }));
  });

  async function load(path: string, cursor?: string) {
    const page = await get<Discussion[]>(path + '/discussion' + (cursor ? '?before=' + cursor : ''), signal);
    if (cursor) posts.value.push(...page);
    else posts.value = page;
    before.value = page.length === 100 ? page.at(-1)!.id : undefined;
  }

  return { posts, questions, before, load };
}
