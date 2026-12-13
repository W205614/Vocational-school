<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { get, write } from '../../../../packages/shared/src/client';
import type { LearningReminders } from '../../../../packages/shared/src/learning';
import { useTask, type Row } from '../../../../packages/shared/src/ui';
import Status from '../../../../packages/shared/src/Status.vue';
const task = useTask(),
  reminderTask = useTask(),
  overview = ref<Row & Partial<LearningReminders>>({}),
  rows = ref<Row[]>([]),
  page = ref(1),
  total = ref(0),
  freq = ref<Record<string, number>>({});
const examsUnavailable = computed(
  () =>
    !!reminderTask.error.value ||
    !!overview.value.examReminderError ||
    overview.value.pendingExams == null ||
    overview.value.waitingForGradingExams == null,
);
const repliesUnavailable = computed(
  () =>
    !!reminderTask.error.value ||
    !!overview.value.replyReminderError ||
    overview.value.unreadReplies == null,
);
async function refreshReminders() {
  await reminderTask.run(async () => {
    overview.value = {
      ...overview.value,
      ...(await get<Row & LearningReminders>('/learning-hub/overview')),
    };
  });
}
async function load() {
  await task.run(async () => {
    const [summary, lessons] = await Promise.all([
      get<Row>('/learning-hub/overview'),
      get<Row>('/services/learning/lessons/page?pageNo=' + page.value + '&pageSize=20'),
    ]);
    overview.value = summary;
    rows.value = lessons.list || [];
    total.value = Number(lessons.total || 0);
    for (const row of rows.value)
      freq.value[row.id] = Number(
        row.weekFreq ??
          summary.plans?.find((p: Row) => String(p.courseId) === String(row.courseId))?.weekFreq ??
          3,
      );
  });
}
async function save(row: Row) {
  const ok = await task.run(async () => {
    await write('/services/learning/lessons/plans', 'POST', {
      courseId: row.courseId,
      freq: freq.value[row.id],
    });
    return true;
  });
  if (ok) {
    await load();
    task.message.value = '学习计划已保存';
  }
}
function expired(row: Row) {
  return (
    Number(row.status) === 3 ||
    (!!row.expireTime && new Date(row.expireTime).getTime() < Date.now())
  );
}
onMounted(load);
</script>
<template>
  <section class="learning-hub">
    <div class="section-heading">
      <div>
        <h1>我的学习</h1>
        <p>继续课程、提交作品，查看班级安排。</p>
      </div>
      <RouterLink to="/">发现更多课程 →</RouterLink>
    </div>
    <Status :busy="task.busy.value" :error="task.error.value" :message="task.message.value" />
    <section class="learning-actions" aria-label="下一步学习">
      <article v-if="overview.continueLearning" class="card">
        <h2>接着上次学</h2>
        <p>{{ rows.find((row) => String(row.courseId) === String(overview.continueLearning.courseId))
          ?.courseName || '最近学习的课程' }}</p>
        <RouterLink class="hero-cta" :to="{
          path: '/courses/' + overview.continueLearning.courseId,
          query: { sectionId: overview.continueLearning.sectionId, moment: overview.continueLearning.moment },
        }">从上次进度继续 →</RouterLink>
      </article>
      <article v-if="overview.activeAttempt" class="card">
        <h2>继续答卷</h2>
        <RouterLink :to="{ path: '/exams', query: { attemptId: overview.activeAttempt.attemptId } }">
          打开进行中的答卷 →
        </RouterLink>
      </article>
      <article v-if="overview.pendingReview" class="card">
        <h2>今日错题复习</h2>
        <RouterLink :to="{ path: '/review', query: {
          attemptId: overview.pendingReview.attemptId, questionId: overview.pendingReview.questionId
        } }">打开建议复习的错题 →</RouterLink>
      </article>
      <article class="card">
        <h2>班级任务</h2>
        <p>查看课节日程、待交作业、班级考试和成绩。</p>
        <RouterLink to="/classrooms">进入我的班级 →</RouterLink>
      </article>
      <article class="card">
        <h2>课程实操</h2>
        <p>查看作品要求，提交练习或按教师反馈修改。</p>
        <RouterLink to="/practice">实操作业 →</RouterLink>
      </article>
    </section>
    <div class="study-summary">
      <div>
        <span>本周完成</span><strong>{{ overview.weekFinished ?? 0 }} <small>小节</small></strong>
      </div>
      <div>
        <span>本周计划</span><strong>{{ overview.weekTotalPlan ?? 0 }} <small>小节</small></strong>
      </div>
      <div>
        <span>本周积分</span><strong>{{ overview.weekPoints ?? 0 }}</strong
        ><RouterLink to="/points">查看积分 →</RouterLink>
      </div>
      <div aria-label="考试提醒">
        <span>待完成考试</span><strong>{{ examsUnavailable ? '—' : overview.pendingExams }}</strong
        ><small v-if="!examsUnavailable">待评分 {{ overview.waitingForGradingExams }} 场</small
        ><small v-else role="status">{{
          task.busy.value || reminderTask.busy.value
            ? '提醒加载中'
            : overview.examReminderError || reminderTask.error.value || '考试提醒暂不可用'
        }}</small
        ><RouterLink to="/exams">前往考试 →</RouterLink>
      </div>
    </div>
    <div class="study-shortcuts">
      <RouterLink to="/notes">私人笔记 →</RouterLink
      ><RouterLink to="/review">错题复习 →</RouterLink>
      <div aria-label="互动通知提醒">
        <RouterLink to="/messages">回复与通知 →</RouterLink
        ><small v-if="!repliesUnavailable">未读互动通知 {{ overview.unreadReplies }} 条</small
        ><small v-else role="status">{{
          task.busy.value || reminderTask.busy.value
            ? '提醒加载中'
            : overview.replyReminderError || reminderTask.error.value || '未读互动通知暂不可用'
        }}</small
        ><small class="muted">课程回复、采纳等互动消息</small>
      </div>
      <el-button
        v-if="!task.busy.value && (examsUnavailable || repliesUnavailable)"
        text
        :disabled="reminderTask.busy.value"
        @click="refreshReminders"
        >重试提醒</el-button
      >
    </div>
    <h2>继续学习</h2>
    <div class="learning-list">
      <article v-for="row in rows" :key="row.id" class="card learning-row">
        <div>
          <p>
            {{ expired(row) ? '学习权益已失效' : Number(row.status) === 2 ? '已学完' : '学习中' }}
          </p>
          <h3>
            <RouterLink :to="'/courses/' + row.courseId">{{ row.courseName }}</RouterLink>
          </h3>
          <p>已学 {{ row.learnedSections || 0 }} / {{ row.sections || 0 }} 小节</p>
          <el-progress
            :percentage="
              row.sections
                ? Math.min(100, Math.round((row.learnedSections / row.sections) * 100))
                : 0
            "
          />
        </div>
        <div class="learning-row-actions">
          <RouterLink class="hero-cta" :to="'/courses/' + row.courseId"
            >{{ expired(row) ? '查看历史' : '继续学习' }} →</RouterLink
          >
          <details v-if="!expired(row)" class="study-plan">
            <summary>设置每周学习计划</summary>
            <p>按小节安排本周目标</p>
            <div class="toolbar">
              <el-input-number
                v-model="freq[row.id]"
                :min="1"
                :max="50"
                aria-label="每周学习小节数"
              /><span>小节 / 周</span
              ><el-button @click="save(row)" :disabled="task.busy.value">保存计划</el-button>
            </div>
          </details>
        </div>
      </article>
    </div>
    <el-empty
      v-if="!task.busy.value && !task.error.value && !rows.length"
      description="还没有课程，选择一门开始吧"
      ><RouterLink to="/">浏览课程 →</RouterLink></el-empty
    ><el-pagination
      v-if="total > 20"
      v-model:current-page="page"
      :total="total"
      :page-size="20"
      layout="prev,pager,next"
      @current-change="load"
    />
    <section v-if="overview.recentAchievements?.length" class="card">
      <h2>最近获得的成就</h2>
      <div class="achievement-list">
        <p v-for="item in overview.recentAchievements" :key="item.code">
          <strong>{{ item.name }}</strong
          ><span>{{ item.awardedAt }}</span>
        </p>
      </div>
    </section>
  </section>
</template>
<style scoped>
.learning-actions {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr));
  gap: 0.75rem;
}
.learning-actions:not(:empty) {
  margin-block: 0.75rem;
}
.learning-actions article {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  margin: 0;
  padding: 20px;
}
.learning-actions h2 { font-size: 20px; margin-bottom: 0; }
.learning-actions p { color: var(--quiet); overflow-wrap: anywhere; }
.learning-actions a { margin-top: auto; }
.study-shortcuts small,
.study-summary [aria-label='考试提醒'] > small {
  display: block;
  line-height: 1.6;
}
</style>
