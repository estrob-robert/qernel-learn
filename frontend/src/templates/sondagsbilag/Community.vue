<template>
	<div class="cm" v-if="data">
		<section class="cm-band sb-on-block">
			<div>
				<div class="sb-label">{{ __('Membership') }}</div>
				<h1 class="sb-cond cm-title">{{ data.batch.title }}</h1>
			</div>
			<div class="cm-who">
				<div class="cm-faces" aria-hidden="true">
					<span v-for="(face, i) in data.faces" :key="i">
						<img v-if="face.image" :src="safeUrl(face.image)" alt="" />
						<template v-else>{{ initial(face.name) }}</template>
					</span>
				</div>
				<div class="sb-label">{{ __('{0} members').format(data.member_count) }}</div>
			</div>
		</section>

		<nav class="cm-tabs" :aria-label="__('Community')">
			<button
				v-for="tab in visibleTabs"
				:key="tab.key"
				type="button"
				class="cm-tab"
				:class="{ 'is-on': current === tab.key }"
				:aria-current="current === tab.key ? 'page' : undefined"
				@click="current = tab.key"
			>
				{{ __(tab.label) }}
			</button>
			<span class="cm-grow" />
			<button
				v-if="data.is_staff"
				type="button"
				class="cm-tab"
				:aria-expanded="picking"
				@click="picking = !picking"
			>
				{{ __('Choose tabs') }}
			</button>
		</nav>
		<div v-if="picking" class="cm-picker" role="group" :aria-label="__('Tabs in this cohort')">
			<label class="cm-check"><input type="checkbox" checked disabled />{{ __('Community') }}</label>
			<label v-for="tab in optionalTabs" :key="tab.key" class="cm-check">
				<input type="checkbox" :checked="data.tabs[tab.key]" @change="toggleTab(tab.key)" />
				{{ __(tab.label) }}
			</label>
		</div>

		<!-- The wall -->
		<div v-if="current === 'community'" class="cm-wrap cm-feed">
			<div class="cm-main">
				<form class="cm-compose" @submit.prevent="share">
					<div class="cm-row">
						<span class="cm-av">{{ initial(me) }}</span>
						<textarea
							v-model="draft"
							:aria-label="__('New post')"
							:placeholder="__('Share something with the others')"
							rows="3"
						/>
					</div>
					<img v-if="draftImage" :src="safeUrl(draftImage)" alt="" class="cm-draft-img" />
					<div class="cm-bar">
						<button
							v-for="k in ['win', 'insight']"
							:key="k"
							type="button"
							class="cm-chip"
							:class="{ 'is-on': kind === k }"
							:aria-pressed="kind === k"
							@click="kind = k"
						>
							{{ __(KIND_LABEL[k]) }}
						</button>
						<label class="cm-chip cm-chip--ghost">
							<ImagePlus class="size-[18px]" aria-hidden="true" />
							{{ uploading ? __('Uploading…') : __('Add picture') }}
							<input type="file" accept="image/*" class="sr-only" @change="pickImage" />
						</label>
						<label v-if="data.is_staff" class="cm-check">
							<input v-model="pinDraft" type="checkbox" />{{ __('Pin to the top') }}
						</label>
						<span class="cm-grow" />
						<button
							type="submit"
							class="sb-pill sb-pill--block"
							:disabled="sharing || uploading || (!draft.trim() && !draftImage)"
						>
							{{ __('Share') }}
						</button>
					</div>
				</form>

				<div class="cm-filters" role="group" :aria-label="__('Show')">
					<button
						v-for="f in FILTERS"
						:key="f.key"
						type="button"
						class="cm-chip"
						:class="{ 'is-on': filter === f.key }"
						:aria-pressed="filter === f.key"
						@click="setFilter(f.key)"
					>
						{{ __(f.label) }}
					</button>
				</div>

				<p v-if="!posts.length" class="sb-quote cm-empty">
					{{ __('Nothing here yet. Be the first to share something.') }}
				</p>

				<article
					v-for="post in posts"
					:key="post.name"
					class="cm-post"
					:class="{ 'is-pinned': post.pinned }"
				>
					<header class="cm-ph">
						<span class="cm-av cm-av--soft">
							<img v-if="post.author.image" :src="safeUrl(post.author.image)" alt="" />
							<template v-else>{{ initial(post.author.name) }}</template>
						</span>
						<div>
							<div class="cm-nm">{{ post.author.full_name }}</div>
							<div class="cm-mt">{{ when(post.creation) }}</div>
						</div>
						<span class="cm-kind">
							<Pin v-if="post.pinned" class="size-3" aria-hidden="true" />
							{{ post.pinned ? __('Pinned') : __(KIND_LABEL[post.kind]) }}
						</span>
					</header>
					<p v-if="post.content && post.kind === 'insight'" class="sb-quote cm-quote">{{ post.content }}</p>
					<p v-else-if="post.content" class="cm-text">{{ post.content }}</p>
					<img v-if="post.image" :src="safeUrl(post.image)" alt="" class="cm-img" loading="lazy" />
					<div class="cm-acts">
						<button
							type="button"
							class="cm-act"
							:class="{ 'is-on': post.liked }"
							:aria-pressed="post.liked"
							:aria-label="__('Heart')"
							@click="like(post)"
						>
							<Heart class="size-[22px]" :fill="post.liked ? 'currentColor' : 'none'" aria-hidden="true" />
							{{ post.likes }}
						</button>
						<button
							type="button"
							class="cm-act"
							:aria-expanded="Boolean(open[post.name])"
							@click="open[post.name] = !open[post.name]"
						>
							<MessageSquare class="size-[22px]" aria-hidden="true" />
							{{ post.comments.length ? post.comments.length : __('Comment') }}
						</button>
						<span class="cm-grow" />
						<button v-if="data.is_staff" type="button" class="cm-act cm-act--small" @click="pin(post)">
							{{ post.pinned ? __('Unpin') : __('Pin') }}
						</button>
						<button v-if="post.can_delete" type="button" class="cm-act cm-act--small" @click="remove(post)">
							{{ __('Delete') }}
						</button>
					</div>
					<div v-if="open[post.name]" class="cm-cmts">
						<div v-for="c in post.comments" :key="c.name" class="cm-cmt">
							<span class="cm-av cm-av--soft cm-av--sm">{{ initial(c.author.name) }}</span>
							<div class="cm-bub">
								<b>{{ c.author.full_name }}</b>{{ c.content }}
							</div>
						</div>
						<form class="cm-reply" @submit.prevent="comment(post)">
							<input
								v-model="replies[post.name]"
								:aria-label="__('Write a comment')"
								:placeholder="__('Write a comment')"
							/>
							<button type="submit" class="cm-send" :aria-label="__('Send')">
								<ArrowRight class="size-5" aria-hidden="true" />
							</button>
						</form>
					</div>
				</article>
			</div>

			<aside class="cm-aside">
				<div v-if="data.tabs.live && data.live.length" class="cm-live sb-on-block">
					<div class="sb-label">{{ __('Next live session') }}</div>
					<h3 class="sb-cond">{{ data.live[0].title }}</h3>
					<div class="cm-when">{{ dayAndTime(data.live[0]) }}</div>
					<a
						v-if="data.live[0].join_url"
						:href="safeUrl(data.live[0].join_url)"
						v-external
						class="sb-pill sb-pill--on-block"
					>
						{{ __('Join') }}
					</a>
				</div>
				<button
					v-if="data.tabs.recordings && data.latest_recording"
					type="button"
					class="cm-vid"
					@click="current = 'recordings'"
				>
					<img v-if="data.latest_recording.thumbnail" :src="safeUrl(data.latest_recording.thumbnail)" alt="" />
					<span class="cm-vid-in">
						<span class="sb-label">{{ __('New in Videos') }}</span>
						<span class="sb-cond cm-vid-title">{{ data.latest_recording.title }}</span>
						<span class="cm-ul">{{ __('Watch the recording') }}</span>
					</span>
				</button>
				<div v-if="data.new_members.length">
					<div class="sb-label cm-muted">{{ __('New members') }}</div>
					<div v-for="(m, i) in data.new_members" :key="i" class="cm-mem">
						<span class="cm-av cm-av--soft">{{ initial(m.name) }}</span>
						<div>{{ m.name }}<small>{{ __('Joined {0}').format(monthName(m.joined)) }}</small></div>
					</div>
				</div>
			</aside>
		</div>

		<!-- Recordings -->
		<div v-else-if="current === 'recordings'" class="cm-wrap">
			<div class="cm-shead">
				<h2 class="sb-cond">{{ __('Recordings') }}</h2>
				<span class="sb-quote">{{ __('{0} recordings').format(recordings.length) }}</span>
				<span class="cm-grow" />
				<button v-if="data.is_staff" type="button" class="sb-pill sb-pill--block" @click="adding = !adding">
					{{ __('Add recording') }}
				</button>
			</div>
			<form v-if="adding" class="cm-add" @submit.prevent="addRecording">
				<label>{{ __('Title') }}<input v-model="rec.title" required /></label>
				<label>{{ __('Video address (embed)') }}<input v-model="rec.embed_url" type="url" required placeholder="https://" /></label>
				<label>{{ __('Date') }}<input v-model="rec.recorded_on" placeholder="DD.MM.YYYY" /></label>
				<label>{{ __('Kind') }}<input v-model="rec.kind" /></label>
				<label>{{ __('Minutes') }}<input v-model="rec.duration_minutes" inputmode="numeric" /></label>
				<button type="submit" class="sb-pill sb-pill--block">{{ __('Save') }}</button>
			</form>
			<p v-if="!recordings.length" class="sb-quote cm-empty">{{ __('No recordings yet.') }}</p>
			<template v-else>
				<div class="cm-player">
					<iframe
						:src="safeUrl(featured.embed_url)"
						:title="featured.title"
						allow="autoplay; fullscreen; picture-in-picture"
						allowfullscreen
						loading="lazy"
					/>
				</div>
				<div class="cm-pcap">
					<div class="sb-label cm-muted">{{ recMeta(featured) }}</div>
					<h3 class="sb-cond">{{ featured.title }}</h3>
				</div>
				<div class="cm-vgrid">
					<button
						v-for="(r, i) in recordings"
						:key="r.name"
						type="button"
						class="cm-vt"
						:class="{ 'is-on': i === pick }"
						@click="pick = i"
					>
						<span class="cm-th">
							<img v-if="r.thumbnail" :src="safeUrl(r.thumbnail)" alt="" />
							<span v-if="r.duration_minutes" class="cm-len">{{ minutes(r.duration_minutes) }}</span>
						</span>
						<span class="cm-mt">{{ recMeta(r) }}</span>
						<span class="sb-cond cm-vt-title">{{ r.title }}</span>
					</button>
				</div>
			</template>
		</div>

		<div v-else-if="current === 'live'" class="cm-wrap">
			<p v-if="!data.live.length" class="sb-quote cm-empty">{{ __('No live sessions planned.') }}</p>
			<div v-for="(l, i) in data.live" :key="i" class="cm-rowl">
				<div class="sb-cond cm-d">{{ shortDate(l.date) }}</div>
				<div>
					<h3 class="sb-cond">{{ l.title }}</h3>
					<div class="cm-mt">{{ dayAndTime(l) }}</div>
				</div>
				<a v-if="l.join_url" :href="safeUrl(l.join_url)" v-external class="sb-pill sb-pill--block">{{ __('Join') }}</a>
			</div>
		</div>

		<div v-else-if="current === 'announcements'" class="cm-wrap">
			<Announcements v-if="batchDetail.data" :batch="batchDetail" />
		</div>

		<div v-else-if="current === 'info'" class="cm-wrap cm-info">
			<h2 class="sb-cond">{{ __('About the community') }}</h2>
			<div
				v-if="batchDetail.data?.batch_details"
				class="cm-details"
				v-safe-html:rich="batchDetail.data.batch_details"
			/>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { call, createResource, toast, useFileUpload, usePageMeta } from 'frappe-ui'
import { ArrowRight, Heart, ImagePlus, MessageSquare, Pin } from 'lucide-vue-next'
import Announcements from '@/pages/Batches/components/Announcements.vue'
import { safeUrl } from '@/utils/safeUrl'
import { usersStore } from '@/stores/user'

const props = defineProps<{ batchName: string }>()

const KIND_LABEL: Record<string, string> = { win: 'Win', insight: 'Insight', picture: 'Picture' }
const FILTERS = [
	{ key: '', label: 'All' },
	{ key: 'win', label: 'Wins' },
	{ key: 'insight', label: 'Insights' },
	{ key: 'picture', label: 'Pictures' },
]
const TABS = [
	{ key: 'community', label: 'Community' },
	{ key: 'recordings', label: 'Videos' },
	{ key: 'live', label: 'Live sessions' },
	{ key: 'announcements', label: 'Announcements' },
	{ key: 'info', label: 'Information' },
]

const { userResource } = usersStore()
const me = computed(() => userResource.data?.full_name || '')

const page = createResource({
	url: 'lms.qernel_community.community',
	makeParams: () => ({ batch: props.batchName }),
	auto: true,
})
const data = computed(() => page.data)
const batchDetail = createResource({
	url: 'lms.lms.utils.get_batch_details',
	makeParams: () => ({ batch: props.batchName }),
	auto: true,
})

usePageMeta(() => ({ title: data.value?.batch?.title || __('Community') }))

const current = ref('community')
const picking = ref(false)
const optionalTabs = TABS.slice(1)
const visibleTabs = computed(() =>
	TABS.filter((t) => t.key === 'community' || data.value?.tabs?.[t.key])
)

const toggleTab = async (key: string) => {
	const tabs = { ...data.value.tabs, [key]: !data.value.tabs[key] }
	data.value.tabs = await call('lms.qernel_community.set_tabs', {
		batch: props.batchName,
		tabs: JSON.stringify(tabs),
	})
	if (!data.value.tabs[current.value] && current.value !== 'community') current.value = 'community'
}

// ---------------------------------------------------------------- the wall

const posts = ref<any[]>([])
watch(
	() => page.data,
	(value) => {
		if (value) posts.value = value.posts
	},
	{ immediate: true }
)
const filter = ref('')
const setFilter = async (key: string) => {
	filter.value = key
	posts.value = await call('lms.qernel_community.posts', {
		batch: props.batchName,
		kind: key || undefined,
	})
}
const reload = () => setFilter(filter.value)

const open = reactive<Record<string, boolean>>({})
const replies = reactive<Record<string, string>>({})
const draft = ref('')
const kind = ref('win')
const pinDraft = ref(false)
const draftImage = ref('')
const uploading = ref(false)
const sharing = ref(false)
const fileUpload = useFileUpload()

const pickImage = async (event: Event) => {
	const file = (event.target as HTMLInputElement).files?.[0]
	if (!file) return
	uploading.value = true
	try {
		const uploaded: any = await fileUpload.upload(file, { private: true })
		draftImage.value = uploaded?.file_url || ''
	} catch (e) {
		toast.error(__('The picture could not be uploaded.'))
	} finally {
		uploading.value = false
	}
}

const share = async () => {
	if (sharing.value) return
	sharing.value = true
	try {
		await call('lms.qernel_community.add_post', {
			batch: props.batchName,
			kind: draftImage.value && !draft.value.trim() ? 'picture' : kind.value,
			content: draft.value,
			image: draftImage.value || undefined,
			pinned: pinDraft.value ? 1 : 0,
		})
		draft.value = ''
		draftImage.value = ''
		pinDraft.value = false
		await reload()
	} catch (e: any) {
		toast.error(e?.messages?.[0] || __('Could not share the post.'))
	} finally {
		sharing.value = false
	}
}

const like = async (post: any) => {
	const res = await call('lms.qernel_community.toggle_like', { post: post.name })
	post.liked = res.liked
	post.likes = res.likes
}

const comment = async (post: any) => {
	const text = (replies[post.name] || '').trim()
	if (!text) return
	await call('lms.qernel_community.add_comment', { post: post.name, content: text })
	replies[post.name] = ''
	await reload()
	open[post.name] = true
}

const pin = async (post: any) => {
	await call('lms.qernel_community.pin_post', { post: post.name, pinned: post.pinned ? 0 : 1 })
	await reload()
}

const remove = async (post: any) => {
	if (!window.confirm(__('Delete this post?'))) return
	await call('lms.qernel_community.delete_post', { post: post.name })
	await reload()
}

// ---------------------------------------------------------------- recordings

const recordingsRes = createResource({
	url: 'lms.qernel_community.recordings',
	makeParams: () => ({ batch: props.batchName }),
	auto: true,
})
const recordings = computed<any[]>(() => recordingsRes.data || [])
const pick = ref(0)
const featured = computed(() => recordings.value[pick.value] || recordings.value[0])
const adding = ref(false)
const rec = reactive({ title: '', embed_url: '', recorded_on: '', kind: '', duration_minutes: '' })

const addRecording = async () => {
	const [d, m, y] = rec.recorded_on.split('.')
	await call('lms.qernel_community.add_recording', {
		batch: props.batchName,
		title: rec.title,
		embed_url: rec.embed_url,
		recorded_on: y && m && d ? `${y}-${m.padStart(2, '0')}-${d.padStart(2, '0')}` : undefined,
		kind: rec.kind,
		duration_minutes: rec.duration_minutes,
	})
	Object.assign(rec, { title: '', embed_url: '', recorded_on: '', kind: '', duration_minutes: '' })
	adding.value = false
	await recordingsRes.reload()
	pick.value = 0
}

// ---------------------------------------------------------------- formatting (24 hours)

const initial = (name?: string) => (name || '?').trim().charAt(0).toUpperCase()
const pad = (n: number) => String(n).padStart(2, '0')
const shortDate = (value: string) => {
	const d = new Date(`${value}T00:00:00`)
	return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}`
}
const weekday = (d: Date) => d.toLocaleDateString((window as any).lang || 'nb', { weekday: 'long' })
const when = (value: string) => {
	const d = new Date(value.replace(' ', 'T'))
	const now = new Date()
	const time = `${pad(d.getHours())}:${pad(d.getMinutes())}`
	const days = Math.floor((now.setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5)
	if (days === 0) return __('Today {0}').format(time)
	if (days === 1) return __('Yesterday {0}').format(time)
	if (days < 7) return `${capitalise(weekday(d))} ${time}`
	return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${time}`
}
const capitalise = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const dayAndTime = (l: any) => {
	const d = new Date(`${l.date}T00:00:00`)
	return `${capitalise(weekday(d))} ${shortDate(l.date)}${l.time ? ` · ${l.time}` : ''}`
}
const monthName = (value: string) =>
	new Date(`${value}T00:00:00`).toLocaleDateString((window as any).lang || 'nb', { month: 'long' })
const minutes = (n: number) =>
	n >= 60 ? __('{0} h {1} min').format(Math.floor(n / 60), pad(n % 60)) : __('{0} min').format(n)
const recMeta = (r: any) =>
	[r.recorded_on ? shortDate(r.recorded_on) : '', r.kind, r.duration_minutes ? minutes(r.duration_minutes) : '']
		.filter(Boolean)
		.join(' · ')
</script>

<style>
html[data-template='magasin-sondagsbilag'] .cm {
	--cm-gap: 32px;
	padding-bottom: 24px;
}
.cm-band {
	margin: 0 var(--cm-gap);
	display: grid;
	grid-template-columns: minmax(0, 1fr) auto;
	align-items: end;
	gap: 40px;
	padding: 34px 56px 40px;
}
.cm-title {
	font-size: clamp(56px, 9vw, 132px);
	margin: 14px 0 0;
	overflow-wrap: anywhere;
}
.cm-who {
	display: flex;
	flex-direction: column;
	align-items: flex-end;
	gap: 14px;
}
.cm-faces {
	display: flex;
}
.cm-faces span {
	width: 40px;
	height: 40px;
	border-radius: 50%;
	margin-left: -10px;
	display: grid;
	place-items: center;
	overflow: hidden;
	font-weight: 800;
	font-size: 14px;
	background: var(--q-on-block);
	color: var(--q-block);
	box-shadow: 0 0 0 3px var(--q-block);
}
.cm-faces img {
	width: 100%;
	height: 100%;
	object-fit: cover;
}
.cm-tabs {
	display: flex;
	gap: 36px;
	margin: 0 var(--cm-gap);
	padding: 0 56px;
	border-bottom: 2px solid var(--sb-ink);
	overflow-x: auto;
	scrollbar-width: none;
}
.cm-tab {
	flex: none;
	font-family: var(--q-font-heading);
	font-stretch: 75%;
	font-weight: 800;
	font-size: 16px;
	letter-spacing: 0.06em;
	text-transform: uppercase;
	color: var(--sb-ink-2);
	padding: 20px 0 16px;
	border-bottom: 4px solid transparent;
	margin-bottom: -2px;
}
.cm-tab.is-on {
	color: var(--sb-ink);
	border-bottom-color: var(--q-block);
}
.cm-tab:hover {
	color: var(--sb-ink);
}
.cm-grow {
	flex: 1;
}
.cm-picker {
	margin: 0 var(--cm-gap);
	padding: 18px 56px;
	display: flex;
	gap: 28px;
	flex-wrap: wrap;
	background: var(--sb-tint);
}
.cm-check {
	display: inline-flex;
	align-items: center;
	gap: 10px;
	font-size: 15px;
	color: var(--sb-ink-2);
	min-height: 44px;
}
.cm-check input {
	width: 20px;
	height: 20px;
	accent-color: var(--q-block);
	margin: 0;
}
.cm-wrap {
	padding: 36px 88px 40px;
}
.cm-feed {
	display: grid;
	grid-template-columns: minmax(0, 1fr) 320px;
	gap: 48px;
	align-items: start;
}
.cm-compose {
	background: var(--sb-tint);
	padding: 22px 24px 20px;
	display: flex;
	flex-direction: column;
	gap: 16px;
}
.cm-row {
	display: flex;
	gap: 16px;
	align-items: flex-start;
}
.cm-compose textarea {
	flex: 1;
	min-height: 72px;
	background: transparent;
	border: 0;
	resize: vertical;
	font: 400 18px/1.5 var(--q-font-body);
	color: var(--sb-ink);
	padding: 8px 0;
}
.cm-compose textarea:focus {
	box-shadow: none;
}
.cm-compose textarea::placeholder {
	color: var(--sb-ink-2);
}
.cm-draft-img {
	max-height: 220px;
	width: auto;
	align-self: flex-start;
}
.cm-bar {
	display: flex;
	align-items: center;
	gap: 10px;
	flex-wrap: wrap;
}
.cm-chip {
	display: inline-flex;
	align-items: center;
	gap: 8px;
	min-height: 44px;
	padding: 0 16px;
	border-radius: 99px;
	cursor: pointer;
	font: 700 12px var(--q-font-body);
	letter-spacing: 0.12em;
	text-transform: uppercase;
	color: var(--q-accent);
	box-shadow: inset 0 0 0 1.5px var(--q-accent);
}
.cm-chip.is-on {
	background: var(--q-block);
	color: var(--q-on-block);
	box-shadow: none;
}
.cm-chip--ghost {
	box-shadow: none;
	color: var(--sb-ink-2);
}
.cm-av {
	width: 40px;
	height: 40px;
	flex: none;
	border-radius: 50%;
	background: var(--q-block);
	color: var(--q-on-block);
	display: grid;
	place-items: center;
	overflow: hidden;
	font-weight: 800;
	font-size: 15px;
}
.cm-av img {
	width: 100%;
	height: 100%;
	object-fit: cover;
}
.cm-av--soft {
	background: var(--sb-tint);
	color: var(--q-accent);
}
.cm-av--sm {
	width: 34px;
	height: 34px;
	font-size: 13px;
}
.cm-filters {
	display: flex;
	gap: 8px;
	margin: 30px 0 8px;
	flex-wrap: wrap;
}
.cm-empty {
	font-size: 24px;
	color: var(--sb-ink-2);
	margin: 28px 0;
}
.cm-post {
	padding: 28px 0;
	border-bottom: 1px solid var(--sb-rule);
}
.cm-post.is-pinned {
	background: var(--sb-paper);
	border: 0;
	padding: 26px 28px;
	margin-top: 20px;
	box-shadow: inset 0 0 0 1.5px var(--sb-rule);
}
.cm-ph {
	display: flex;
	align-items: center;
	gap: 14px;
}
.cm-nm {
	font-weight: 700;
	font-size: 17px;
}
.cm-mt {
	font-size: 14px;
	color: var(--sb-ink-2);
	margin-top: 3px;
}
.cm-kind {
	margin-left: auto;
	display: inline-flex;
	align-items: center;
	gap: 6px;
	font: 700 11px var(--q-font-body);
	letter-spacing: 0.12em;
	text-transform: uppercase;
	padding: 6px 11px;
	border-radius: 99px;
	background: var(--sb-tint);
	color: var(--q-accent);
}
.cm-text {
	font-size: 19px;
	line-height: 1.55;
	margin: 16px 0 0;
	max-width: 62ch;
	white-space: pre-line;
}
.cm-quote {
	font-size: 34px;
	line-height: 1.22;
	margin: 18px 0 0;
	color: var(--q-accent);
	max-width: 28ch;
	white-space: pre-line;
}
.cm-img {
	width: 100%;
	max-height: 560px;
	object-fit: cover;
	display: block;
	margin-top: 18px;
}
.cm-acts {
	display: flex;
	align-items: center;
	gap: 6px;
	margin-top: 14px;
}
.cm-act {
	display: inline-flex;
	align-items: center;
	gap: 8px;
	min-height: 44px;
	padding: 0 12px;
	margin-left: -12px;
	margin-right: 8px;
	border-radius: 99px;
	font-weight: 700;
	font-size: 15px;
	color: var(--sb-ink-2);
}
.cm-act:hover {
	color: var(--sb-ink);
}
.cm-act.is-on {
	color: var(--q-accent);
}
.cm-act--small {
	margin-left: 0;
	font: 700 11px var(--q-font-body);
	letter-spacing: 0.12em;
	text-transform: uppercase;
}
.cm-cmts {
	margin: 8px 0 0 54px;
	display: flex;
	flex-direction: column;
	gap: 14px;
}
.cm-cmt {
	display: flex;
	gap: 12px;
}
.cm-bub {
	background: var(--sb-tint);
	padding: 12px 16px;
	font-size: 16px;
	line-height: 1.45;
	white-space: pre-line;
}
.cm-bub b {
	display: block;
	font-size: 14px;
	margin-bottom: 3px;
}
.cm-reply {
	display: flex;
	gap: 10px;
	align-items: center;
}
.cm-reply input {
	flex: 1;
	min-height: 44px;
	padding: 0 16px;
	border-radius: 99px;
	border: 0;
	background: transparent;
	box-shadow: inset 0 0 0 1.5px var(--sb-rule);
	font-size: 16px;
	color: var(--sb-ink);
}
.cm-send {
	width: 44px;
	height: 44px;
	border-radius: 50%;
	display: grid;
	place-items: center;
	background: var(--q-block);
	color: var(--q-on-block);
	flex: none;
}
.cm-aside {
	display: flex;
	flex-direction: column;
	gap: 24px;
}
.cm-live {
	padding: 24px 26px 26px;
}
.cm-live h3 {
	font-size: 36px;
	margin: 12px 0 6px;
	overflow-wrap: anywhere;
}
.cm-when {
	font-size: 17px;
	margin-bottom: 20px;
}
.cm-vid {
	display: block;
	text-align: left;
	background: var(--sb-tint);
	width: 100%;
}
.cm-vid img {
	width: 100%;
	aspect-ratio: 16 / 9;
	object-fit: cover;
	display: block;
}
.cm-vid-in {
	display: flex;
	flex-direction: column;
	gap: 10px;
	padding: 18px 20px 22px;
}
.cm-vid-title {
	font-size: 30px;
}
.cm-ul {
	align-self: flex-start;
	font-weight: 700;
	font-size: 15px;
	border-bottom: 2px solid currentColor;
	padding-bottom: 2px;
}
.cm-muted {
	color: var(--sb-ink-2);
}
.cm-mem {
	display: flex;
	align-items: center;
	gap: 12px;
	font-size: 16px;
	margin-top: 12px;
}
.cm-mem small {
	display: block;
	color: var(--sb-ink-2);
	font-size: 13px;
}
.cm-shead {
	display: flex;
	align-items: baseline;
	gap: 24px;
	margin-bottom: 22px;
	flex-wrap: wrap;
}
.cm-shead h2,
.cm-info h2 {
	font-size: clamp(52px, 6vw, 84px);
	margin: 0;
}
.cm-shead .sb-quote {
	font-size: 22px;
	color: var(--sb-ink-2);
}
.cm-add {
	display: grid;
	grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
	gap: 16px;
	align-items: end;
	background: var(--sb-tint);
	padding: 22px 24px;
	margin-bottom: 28px;
}
.cm-add label {
	display: flex;
	flex-direction: column;
	gap: 6px;
	font-size: 14px;
	color: var(--sb-ink-2);
}
.cm-add input {
	min-height: 44px;
	border: 0;
	background: var(--sb-paper);
	box-shadow: inset 0 0 0 1.5px var(--sb-rule);
	padding: 0 12px;
	font-size: 16px;
	color: var(--sb-ink);
}
.cm-player {
	position: relative;
	aspect-ratio: 16 / 9;
	background: var(--sb-ink);
}
.cm-player iframe {
	position: absolute;
	inset: 0;
	width: 100%;
	height: 100%;
	border: 0;
}
.cm-pcap {
	padding: 20px 0 8px;
}
.cm-pcap h3 {
	font-size: clamp(36px, 4.5vw, 58px);
	margin: 8px 0 0;
	max-width: 18ch;
}
.cm-vgrid {
	display: grid;
	grid-template-columns: repeat(3, minmax(0, 1fr));
	gap: 28px 24px;
	margin-top: 28px;
}
.cm-vt {
	display: flex;
	flex-direction: column;
	gap: 10px;
	text-align: left;
}
.cm-th {
	position: relative;
	display: block;
	aspect-ratio: 16 / 9;
	background: var(--sb-tint);
}
.cm-th img {
	width: 100%;
	height: 100%;
	object-fit: cover;
	display: block;
}
.cm-len {
	position: absolute;
	right: 10px;
	bottom: 10px;
	background: var(--sb-page);
	color: var(--sb-ink);
	border-radius: 99px;
	padding: 5px 10px;
	font-weight: 700;
	font-size: 13px;
}
.cm-vt-title {
	font-size: 26px;
}
.cm-vt.is-on .cm-vt-title {
	color: var(--q-accent);
}
.cm-vt:hover .cm-vt-title {
	text-decoration: underline;
	text-underline-offset: 4px;
}
.cm-rowl {
	display: grid;
	grid-template-columns: 150px minmax(0, 1fr) auto;
	gap: 24px;
	align-items: center;
	padding: 22px 0;
	border-bottom: 1px solid var(--sb-rule);
}
.cm-d {
	font-size: 44px;
	color: var(--q-accent);
}
.cm-rowl h3 {
	font-size: 30px;
	margin: 0 0 4px;
}
.cm-details {
	margin-top: 24px;
	max-width: 65ch;
	font-size: 19px;
	line-height: 1.6;
}
.cm-tab:focus-visible,
.cm-chip:focus-visible,
.cm-act:focus-visible,
.cm-vt:focus-visible,
.cm-vid:focus-visible,
.cm-send:focus-visible {
	outline: 3px solid var(--q-accent);
	outline-offset: 3px;
}

@media (max-width: 860px) {
	html[data-template='magasin-sondagsbilag'] .cm {
		--cm-gap: 12px;
	}
	.cm-band {
		grid-template-columns: 1fr;
		gap: 12px;
		padding: 16px 20px 20px;
	}
	.cm-title {
		font-size: 64px;
		margin-top: 10px;
	}
	.cm-who {
		flex-direction: row;
		justify-content: space-between;
		align-items: center;
	}
	/* Four tabs fit a 390px phone; a fifth scrolls. */
	.cm-tabs {
		gap: 16px;
		padding: 0 6px;
	}
	.cm-tab {
		font-size: 13px;
		letter-spacing: 0.04em;
		padding: 16px 0 12px;
	}
	.cm-picker {
		padding: 12px 16px;
		gap: 8px 18px;
	}
	.cm-wrap {
		padding: 16px 0 24px;
	}
	.cm-feed {
		grid-template-columns: 1fr;
		gap: 24px;
	}
	.cm-compose {
		margin: 0 12px;
		padding: 14px;
	}
	.cm-filters {
		margin: 16px 18px 4px;
		flex-wrap: nowrap;
		overflow-x: auto;
		scrollbar-width: none;
	}
	.cm-post {
		padding: 20px 18px;
	}
	.cm-post.is-pinned {
		margin: 12px 12px 0;
		padding: 18px 16px;
	}
	.cm-text {
		font-size: 17px;
	}
	.cm-quote {
		font-size: 27px;
	}
	.cm-img {
		width: calc(100% + 36px);
		margin: 14px -18px 0;
		max-height: none;
		aspect-ratio: 4 / 3;
	}
	.cm-cmts {
		margin-left: 0;
	}
	.cm-aside {
		padding: 0 12px;
	}
	.cm-empty,
	.cm-shead,
	.cm-pcap,
	.cm-info,
	.cm-rowl {
		padding-left: 18px;
		padding-right: 18px;
	}
	.cm-vgrid {
		grid-template-columns: 1fr;
		padding: 0 18px;
	}
	.cm-rowl {
		grid-template-columns: 80px minmax(0, 1fr);
	}
	.cm-rowl .sb-pill {
		grid-column: 1 / -1;
	}
	.cm-add {
		margin: 0 12px 20px;
	}
}
</style>
