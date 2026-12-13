import { expect, test } from '@playwright/test';

// Synthetic HTTP responses control the order of reads and the page boundary between a question and its replies.
test('classroom switches isolate delayed reads, drafts and paged discussions', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 900 });
  const teacher = info.project.name === 'admin';
  const prefix = '/api/v2' + (teacher ? '/teacher' : '') + '/learning-hub/classrooms';
  const rooms = ['1', '2'].map((id) => ({ id, name: '实训班 ' + id, state: 'OPEN', capacity: 10, remaining: 9 }));
  const enrollments = rooms.map((classroom) => ({ classroom, member: { id: classroom.id, state: 'ACTIVE' } }));
  await page.addInitScript((admin) => {
    const claims = btoa(JSON.stringify({ user: { userId: '42', roleId: admin ? 3 : 2 } }));
    sessionStorage.setItem('school-token', 'contract.' + claims + '.fixture');
    sessionStorage.setItem('school-admin', String(admin));
  }, teacher);
  let release!: () => void;
  const delayed = new Promise<void>((resolve) => { release = resolve; });
  let answered = false;
  const unexpected: string[] = [];
  await page.route('**/api/v2/**', async (route) => {
    const request = route.request();
    const { pathname, search } = new URL(request.url());
    const path = pathname.slice(prefix.length);
    let data: unknown;
    if (pathname === '/api/v2/environment') data = { mode: 'SIMULATED' };
    else if (pathname === '/api/v2/services/user/users/me') data = { name: '学员' };
    else if (pathname === prefix) data = teacher ? rooms : enrollments;
    else if (pathname.startsWith(prefix + '/') && path.endsWith('/staff')) data = [];
    else if (pathname.startsWith(prefix + '/') && path.endsWith('/members')) {
      if (path === '/1/members') await delayed;
      data = [{ name: '学员 ' + path[1], state: 'ACTIVE' }];
    } else if (pathname.startsWith(prefix + '/') && path.endsWith('/pending')) {
      data = { assignments: 0, exams: 0, questions: answered ? 0 : 1, grades: 0 };
    } else if (pathname.startsWith(prefix + '/') && path.endsWith('/grades')) data = { items: [] };
    else if (pathname === prefix + '/1' || pathname === prefix + '/2') {
      if (path === '/1') await delayed;
      data = {
        ...enrollments[Number(path[1]) - 1],
        activities: [{ id: '5', kind: 'ASSIGNMENT', title: '产品实训手册'.repeat(12) }],
      };
    } else if (pathname === prefix + '/2/discussion' && request.method() === 'POST') {
      const { parentId, body } = request.postDataJSON();
      answered = parentId === '1';
      data = { id: '103', parentId, body, staffReply: true };
    } else if (pathname === prefix + '/2/discussion' && !search) {
      data = Array.from({ length: 100 }, (_, i) => ({
        id: String(102 - i), parentId: '2', body: '答复 ' + i, staffReply: true,
      }));
    } else if (pathname === prefix + '/2/discussion' && search === '?before=3') {
      data = [{ id: '2', title: '已答问题' }, { id: '1', title: '未答问题' }];
    } else if (pathname === prefix + '/1/discussion') data = [];
    else {
      unexpected.push(request.method() + ' ' + pathname + search);
      await route.fulfill({ status: 500, json: { code: 500, msg: 'Unexpected request' } });
      return;
    }
    await route.fulfill({ json: { code: 200, data } });
  });

  const initialRead = page.waitForRequest('**' + prefix + (teacher ? '/1/members' : '/1'));
  await page.goto('/classrooms?classId=1');
  await initialRead;
  await page.getByRole('link', { name: '实训班 2' }).click();
  release();
  await expect(page.getByRole('link', { name: '实训班 2' })).toHaveAttribute('aria-current', 'page');
  await expect(page.getByRole('link', { name: '实训班 1' })).toHaveAttribute('aria-current', 'false');
  if (teacher) {
    await expect(page.getByText('学员 2', { exact: true })).toBeVisible();
    await expect(page.getByText('学员 1', { exact: true })).toHaveCount(0);
    await page.getByRole('button', { name: '待答疑 1' }).click();
  } else {
    await expect(page.getByRole('heading', { name: '实训班 2 · 教学安排' })).toBeVisible();
    const title = page.getByRole('button', { name: /作业 · 产品实训手册/ });
    await expect(title).toBeVisible();
    expect(await title.evaluate((el) => el.getBoundingClientRect().right <= window.innerWidth)).toBe(true);
  }
  await page.getByRole('button', { name: '加载较早的答疑' }).click();
  await expect(page.getByText('教学人员 · 答复 99', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: '加载较早的答疑' })).toHaveCount(0);
  if (teacher) {
    await page.getByText('仅看待答疑').click();
    await expect(page.getByRole('heading', { name: '已答问题' })).toHaveCount(0);
    await page.getByRole('button', { name: '回复', exact: true }).click();
    await page.getByRole('textbox', { name: '回复内容' }).fill('教师回复');
    await page.getByRole('button', { name: '发送', exact: true }).click();
    await expect(page.getByRole('button', { name: '待答疑 0' })).toBeVisible();
    await expect(page.getByText('暂无待答疑问题。')).toBeVisible();
  } else {
    await page.getByRole('textbox', { name: '问题标题' }).fill('第二班的草稿');
    await page.getByRole('article').filter({ hasText: '未答问题' }).getByRole('button', { name: '回复' }).click();
    await page.getByRole('textbox', { name: '回复内容' }).fill('此回复属于第二班');
    await page.getByRole('link', { name: '实训班 1' }).click();
    await expect(page.getByRole('heading', { name: '实训班 1 · 教学安排' })).toBeVisible();
    await expect(page.getByRole('textbox', { name: '问题标题' })).toHaveValue('');
    await expect(page.getByRole('textbox', { name: '问题说明' })).toHaveValue('');
  }
  expect(unexpected).toEqual([]);
});
