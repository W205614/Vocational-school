import { accounts, fixture, login, api } from './helpers';
import { test, expect, type Page } from '@playwright/test';
async function operation(page: Page, service: string, op: any) {
  await expect
    .poll(
      async () => {
        op = await api(page, 'GET', '/operations/' + service + '/' + op.operationId);
        return op.status;
      },
      { timeout: 30000 },
    )
    .not.toBe('PENDING');
  return op;
}
test('student notes persist after refresh and reject stale edits', async ({ page }, info) => {
  test.skip(info.project.name !== 'student');
  await login(page, 'student', '/notes');
  const marker = 'Browser note ' + crypto.randomUUID(),
    key = crypto.randomUUID();
  const first = await api(
      page,
      'POST',
      '/notes',
      { courseId: fixture.notesCourse, content: marker },
      key,
    ),
    repeat = await api(
      page,
      'POST',
      '/notes',
      { courseId: fixture.notesCourse, content: marker },
      key,
    );
  expect(repeat.operationId).toBe(first.operationId);
  const result = await operation(page, 'learning', first);
  expect(result.status).toBe('SUCCEEDED');
  const note = result.result;
  await page.reload();
  await expect(page.getByText(marker, { exact: true })).toBeVisible();
  const row = page.locator('article').filter({ has: page.getByText(marker, { exact: true }) });
  await row.getByRole('button', { name: '编辑', exact: true }).click();
  await operation(
    page,
    'learning',
    await api(
      page,
      'PUT',
      '/notes/' + note.id,
      { content: marker + ' concurrent', version: note.version },
      crypto.randomUUID(),
    ),
  );
  await page.locator('textarea').fill(marker + ' stale');
  await page.getByRole('button', { name: '保存', exact: true }).click();
  await expect(
    page
      .getByRole('dialog', { name: '编辑笔记' })
      .getByRole('alert')
      .filter({ hasText: '笔记已删除或被其他编辑更新' }),
  ).toBeVisible();
  expect((await api(page, 'GET', '/notes/' + note.id)).content).toBe(marker + ' concurrent');
});
test('student favorites and access errors remain correct after refresh', async ({ page }, info) => {
  test.skip(info.project.name !== 'student');
  await login(page, 'student', '/favorites');
  await expect(page).toHaveURL(/\/favorites$/);
  const token = await page.evaluate(() => sessionStorage.getItem('school-token'));
  async function setFavorite(method: 'PUT' | 'DELETE') {
    const request = () => page.request.fetch('/api/v2/favorites/1', {
      method,
      headers: { Authorization: 'Bearer ' + token },
    });
    let response = await request();
    if (response.status() === 429) {
      // Other scenarios share this synthetic account and the same gateway quota.
      const retryAfter = Number(response.headers()['retry-after']);
      expect(retryAfter).toBeGreaterThan(0);
      expect(retryAfter).toBeLessThanOrEqual(30);
      await page.waitForTimeout(retryAfter * 1000);
      response = await request();
    }
    expect(response.status()).toBe(200);
    expect((await response.json()).code).toBe(200);
  }
  await setFavorite('PUT');
  await setFavorite('PUT');
  const favoritesAfterReload = page.waitForResponse(
    (response) => new URL(response.url()).pathname === '/api/v2/favorites',
  );
  await page.reload();
  expect((await favoritesAfterReload).status()).toBe(200);
  const savedCourse = page
    .getByRole('link', { name: '查看课程', exact: true })
    .and(page.locator('[href="/courses/1"]'));
  await expect(savedCourse).toBeVisible();
  const forbidden = await page.request.get('/api/v2/admin/payment-conflicts', {
    headers: { Authorization: 'Bearer ' + token, 'user-info': accounts.admin.id, 'user-role': '1' },
  });
  expect(forbidden.status()).toBe(403);
  await setFavorite('DELETE');
  await setFavorite('DELETE');
  await page.reload();
  await expect(page.getByText('暂无记录', { exact: true })).toBeVisible();
});
test('claimed coupons appear in the default own list and survive refresh', async ({
  page,
  browser,
}, info) => {
  test.skip(info.project.name !== 'student');
  const adminContext = await browser.newContext({
      baseURL: process.env.ZXT_ADMIN_URL || 'http://127.0.0.1:23501',
    }),
    admin = await adminContext.newPage();
  const name = 'Coupon ' + crypto.randomUUID().slice(0, 8);
  let coupon: string | undefined;
  try {
    await login(admin, 'admin', '/coupons');
    await api(
      admin,
      'POST',
      '/admin/promotion/coupons',
      {
        name,
        specific: false,
        discountType: 3,
        thresholdAmount: 0,
        discountValue: 10,
        maxDiscountAmount: 10,
        totalNum: 2,
        userLimit: 1,
        obtainWay: 1,
      },
      crypto.randomUUID(),
    );
    const created = await api(
      admin,
      'GET',
      '/admin/promotion/coupons/page?name=' + encodeURIComponent(name) + '&pageNo=1&pageSize=20',
    );
    expect(created.list).toHaveLength(1);
    coupon = String(created.list[0].id);
    await api(
      admin,
      'PUT',
      '/admin/promotion/coupons/' + coupon + '/issue',
      {
        id: coupon,
        issueEndTime: new Date(Date.now() + 86400000).toISOString().slice(0, 19),
        termDays: 7,
      },
      crypto.randomUUID(),
    );
    await login(page, 'student', '/coupons');
    await page
      .locator('.el-table__row')
      .filter({ hasText: name })
      .getByRole('button', { name: '领取', exact: true })
      .click();
    await expect(page.getByRole('alert').filter({ hasText: '领取成功' })).toBeVisible();
    await expect(page.getByRole('status')).toHaveCount(0);
    const listing = page.waitForResponse((r) => r.url().includes('/user-coupons/page?'));
    await page.getByRole('button', { name: '我的优惠券', exact: true }).click();
    const response = await listing;
    expect(response.ok()).toBeTruthy();
    expect(new URL(response.url()).searchParams.has('status')).toBe(false);
    expect((await response.json()).data.list.some((row: any) => String(row.id) === coupon)).toBe(
      true,
    );
    await expect(page.locator('.el-table__row').filter({ hasText: name })).toBeVisible();
    const availableAfterReload = page.waitForResponse((r) =>
      r.url().includes('/services/promotion/coupons/list'),
    );
    await page.reload();
    expect((await availableAfterReload).ok()).toBeTruthy();
    await expect(page.getByRole('status')).toHaveCount(0);
    await page.getByRole('button', { name: '我的优惠券', exact: true }).click();
    await expect(page.locator('.el-table__row').filter({ hasText: name })).toBeVisible();
    const unused = await api(
      page,
      'GET',
      '/services/promotion/user-coupons/page?status=1&pageNo=1&pageSize=100',
    );
    expect(unused.list.some((row: any) => String(row.id) === coupon)).toBe(true);
    const used = await api(
      page,
      'GET',
      '/services/promotion/user-coupons/page?status=2&pageNo=1&pageSize=100',
    );
    expect(used.list.some((row: any) => String(row.id) === coupon)).toBe(false);
    const other = await api(
      admin,
      'GET',
      '/services/promotion/user-coupons/page?pageNo=1&pageSize=100',
    );
    expect(other.list.some((row: any) => String(row.id) === coupon)).toBe(false);
  } finally {
    if (coupon)
      await api(
        admin,
        'PUT',
        '/admin/promotion/coupons/' + coupon + '/pause',
        undefined,
        crypto.randomUUID(),
      );
    await adminContext.close();
  }
});

test('admin reliability pages render real persistent task states', async ({ page }, info) => {
  test.skip(info.project.name !== 'admin');
  await login(page, 'admin', '/reliability');
  const loaded = page.waitForResponse((r) =>
    new URL(r.url()).pathname.endsWith('/admin/operation-failures/trade/page'),
  );
  await page.getByRole('button', { name: '查询服务', exact: true }).click();
  expect((await loaded).status()).toBe(200);
  await expect(page.getByRole('heading', { name: '事件与业务冲突处理' })).toBeVisible();
  await expect(page.locator('.el-alert--error')).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { name: '事件与业务冲突处理' })).toBeVisible();
});
test('teacher workspace exposes scoring without administrator actions', async ({ page }, info) => {
  test.skip(info.project.name !== 'admin');
  await login(page, 'teacher', '/exams');
  await expect(page.getByRole('heading', { name: '待评分考试' })).toBeVisible();
  await expect(page.getByRole('button', { name: '发布不可变试卷版本' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: '失败与补偿任务' })).toHaveCount(0);
});
