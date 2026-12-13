<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { get } from '../../../../packages/shared/src/client';
import { useTask, money, query, type Row } from '../../../../packages/shared/src/ui';
import type { components } from '../../../../packages/shared/src/generated/search';
import ClassroomArt from '../../../../packages/shared/src/ClassroomArt.vue';
import Status from '../../../../packages/shared/src/Status.vue';
import { titleParts, plainTitle } from '../../../../packages/shared/src/highlight';
import { useSession } from '../../../../packages/shared/src/session';
import { formatStudyMinutes, studyDifficulty } from '../../../../packages/shared/src/courseStudyFacts';
import { useRoute, useRouter } from 'vue-router';
const route = useRoute(),
  router = useRouter(),
  session = useSession();

const initial = (key: string) => String(route.query[key] || '');
type Course = components['schemas']['CourseVO'];
type CoursePage = components['schemas']['PageDTOCourseVO'];
const studyTimeRanges: Record<string, { label: string; minStudyMinutes?: number; maxStudyMinutes?: number }> = {
  short: { label: '1 小时以内', maxStudyMinutes: 60 },
  medium: { label: '1 至 3 小时', minStudyMinutes: 61, maxStudyMinutes: 180 },
  long: { label: '3 小时以上', minStudyMinutes: 181 },
};
const appliedKeyword = ref('');
const failedCovers = ref(new Set<string>()),
  task = useTask(),
  keyword = ref(initial('keyword')),
  page = ref(Math.max(1, Number(route.query.pageNo) || 1)),
  rows = ref<Course[]>([]),
  total = ref(0),
  sort = ref(initial('sortBy')),
  categories = ref<Row[]>([]),
  category = ref(initial('categoryIdLv1')),
  free = ref(initial('free')),
  difficulty = ref(initial('difficulty')),
  studyTime = ref(initial('studyTime')),
  hasTrial = ref(initial('hasTrial')),
  categoryError = ref('');
// Keep one request in flight and coalesce rapid filter changes into the latest query.
let pendingLoad = false;
async function load() {
  void router.replace({
    query: Object.fromEntries(
      Object.entries({
        keyword: keyword.value,
        pageNo: page.value > 1 ? String(page.value) : '',
        sortBy: sort.value,
        categoryIdLv1: category.value,
        free: free.value,
        difficulty: difficulty.value,
        studyTime: studyTime.value,
        hasTrial: hasTrial.value,
      }).filter(([, value]) => value !== ''),
    ),
  });
  pendingLoad = true;
  if (task.busy.value) return;
  await task.run(async () => {
    while (pendingLoad) {
      pendingLoad = false;
      const requestedKeyword = keyword.value;
      const range = studyTimeRanges[studyTime.value];
      const result = await get<CoursePage>(
        (session.token ? '/services/search/courses/portal?' : '/public/courses?') +
          query({
            keyword: requestedKeyword,
            pageNo: page.value,
            pageSize: 20,
            sortBy: sort.value,
            isAsc: sort.value === 'price',
            categoryIdLv1: category.value,
            free: free.value,
            difficulty: difficulty.value,
            minStudyMinutes: range?.minStudyMinutes,
            maxStudyMinutes: range?.maxStudyMinutes,
            hasTrial: hasTrial.value,
          }),
      );
      if (!pendingLoad) {
        appliedKeyword.value = requestedKeyword;
        rows.value = result.list || [];
        total.value = Number(result.total || 0);
      }
    }
  });
  if (pendingLoad) void load();
}
function filterCategory(id: string) {
  category.value = id;
  filterCatalog();
}
function filterCatalog() {
  page.value = 1;
  void load();
}
function reset() {
  keyword.value = '';
  category.value = '';
  free.value = '';
  sort.value = '';
  difficulty.value = '';
  studyTime.value = '';
  hasTrial.value = '';
  filterCatalog();
}
onMounted(async () => {
  void load();
  try {
    categories.value = await get<Row[]>(
      session.token ? '/services/course/categorys/list?status=1' : '/public/categories',
    );
  } catch {
    categoryError.value = '课程分类暂时无法加载，仍可搜索课程。';
  }
});
</script>
<template>
  <section class="editorial-hero">
    <div class="editorial-lead">
      <p class="portal-label">职业技能学习与班级教学</p>
      <h1>{{ session.token ? '今天，接着学哪一课？' : '学一门技能，交一份作品' }}</h1>
      <p>跟着课程练习，在班级里提问、交作业，收到教师反馈后再改进。</p>
      <form role="search" class="catalog-search" @submit.prevent="filterCatalog">
        <el-input v-model="keyword" placeholder="搜索课程" aria-label="搜索课程" clearable size="large" />
        <el-button type="primary" native-type="submit" size="large">搜索</el-button>
      </form>
      <nav v-if="session.token" class="portal-shortcuts" aria-label="学习快捷入口">
        <RouterLink to="/learning">继续学习 →</RouterLink>
        <RouterLink to="/classrooms">查看班级任务 →</RouterLink>
        <RouterLink to="/practice">查看作品反馈 →</RouterLink>
      </nav>
    </div>
    <ClassroomArt />
  </section>
  <section class="catalog-content" aria-labelledby="courses">
    <div class="section-heading">
      <h2 id="courses">课程中心</h2>
      <span v-if="!task.busy.value && !task.error.value" class="muted">共 {{ total }} 门课程</span>
      <el-select v-model="sort" aria-label="课程排序" placeholder="综合排序" @change="filterCatalog">
        <el-option label="综合排序" value="" />
        <el-option label="价格由低到高" value="price" />
        <el-option label="学习人数最多" value="sold" />
        <el-option label="最新上架" value="publishTime" />
      </el-select>
    </div>
    <div class="category-index" role="group" aria-label="课程分类">
      <button class="category-button" :aria-pressed="!category" @click="filterCategory('')">全部分类</button>
      <button
        v-for="item in categories"
        :key="item.id"
        class="category-button"
        :aria-pressed="category === String(item.id)"
        :title="(item.children || []).map((c: Row) => c.name).join(' · ')"
        @click="filterCategory(String(item.id))"
      >{{ item.name }}</button>
    </div>
    <p v-if="categoryError">{{ categoryError }}</p>
    <div class="course-filters" role="group" aria-label="筛选课程">
      <button v-for="option in [{ label: '全部课程', value: '' }, { label: '免费课程', value: 'true' }, { label: '付费课程', value: 'false' }]"
        :key="option.value"
        :aria-pressed="free === option.value"
        @click="free = option.value; filterCatalog()"
      >{{ option.label }}</button>
      <el-select v-model="difficulty" placeholder="不限难度" aria-label="筛选课程难度" @change="filterCatalog">
        <el-option label="不限难度" value="" />
        <el-option v-for="(label, level) in studyDifficulty" :key="level" :label="label" :value="level" />
      </el-select>
      <el-select v-model="studyTime" placeholder="不限学习时长" aria-label="筛选预计学习时长" @change="filterCatalog">
        <el-option label="不限学习时长" value="" />
        <el-option v-for="(range, value) in studyTimeRanges" :key="value" :label="range.label" :value="value" />
      </el-select>
      <el-select v-model="hasTrial" placeholder="不限试看" aria-label="筛选试看" @change="filterCatalog">
        <el-option label="不限试看" value="" />
        <el-option label="可试看" value="true" />
        <el-option label="未开放试看" value="false" />
      </el-select>
      <el-button v-if="keyword || category || free || sort || difficulty || studyTime || hasTrial"
        text @click="reset">清除筛选</el-button>
    </div>
    <Status :busy="task.busy.value" :error="task.error.value" />
    <el-button v-if="task.error.value" @click="load">重试加载课程</el-button>
    <div v-else class="grid course-grid">
      <article v-for="(course, i) in rows" :key="course.id" class="course-tile">
        <RouterLink
          :to="'/courses/' + course.id"
          class="cover-link"
          :aria-label="'查看课程：' + plainTitle(course.name, !!appliedKeyword.trim())"
          ><img
            v-if="course.coverUrl && !failedCovers.has(course.id)"
            :src="course.coverUrl"
            class="course-cover"
            loading="lazy"
            :alt="plainTitle(course.name, !!appliedKeyword.trim())"
            @error="failedCovers.add(course.id)"
          />
          <div v-else class="course-cover designed-cover" :class="'cover-tone-' + (i % 4)">
            <small>职学堂</small
            ><strong>{{ plainTitle(course.name, !!appliedKeyword.trim()) }}</strong
            ><span>查看课程目录 →</span>
          </div></RouterLink
        >
        <div class="course-tile-body">
          <h3>
            <RouterLink :to="'/courses/' + course.id"
              ><template
                v-for="(part, index) in titleParts(course.name, !!appliedKeyword.trim())"
                :key="index"
                ><mark v-if="part.highlight">{{ part.text }}</mark
                ><span v-else>{{ part.text }}</span></template
              ></RouterLink
            >
          </h3>
          <p class="muted">讲师：{{ course.teacher || '课程团队' }}</p>
          <p class="course-meta">
            {{ course.sections ?? 0 }} 小节 <span>{{ course.sold || 0 }} 人学习</span>
          </p>
          <dl class="catalog-study-facts" aria-label="选课要点">
            <div><dt>难度</dt><dd>{{ studyDifficulty[course.difficulty ?? ''] || '未填写' }}</dd></div>
            <div><dt>预计学习时长</dt><dd>{{ course.estimatedStudyMinutes
              ? '约 ' + formatStudyMinutes(course.estimatedStudyMinutes) : '未填写' }}</dd></div>
            <div><dt>试看</dt><dd>{{ course.hasTrial === true ? '可试看'
              : course.hasTrial === false ? '未开放试看' : '待确认' }}</dd></div>
          </dl>
          <div class="tile-bottom">
            <strong class="price">{{
              Number(course.price) === 0 ? '免费' : money(course.price)
            }}</strong
            ><RouterLink :to="'/courses/' + course.id">查看课程 →</RouterLink>
          </div>
        </div>
      </article>
    </div>
    <el-empty
      v-if="!task.busy.value && !rows.length && !task.error.value"
      description="没有找到课程"
      ><el-button @click="reset">查看全部课程</el-button></el-empty
    ><el-pagination
      v-if="total > 20 && !task.error.value"
      v-model:current-page="page"
      :page-size="20"
      :total="total"
      layout="prev,pager,next"
      @current-change="load"
    />
  </section>
</template>

<style scoped>
.catalog-study-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(4.5rem, 1fr)); gap: .5rem; margin-block: .75rem; }
.catalog-study-facts dt { font-size: .8rem; }
.catalog-study-facts dd { margin: .15rem 0 0; }
</style>
