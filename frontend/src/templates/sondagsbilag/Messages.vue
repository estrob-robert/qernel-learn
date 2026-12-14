<template>
	<div class="ms">
		<!-- The member: one thread with the site's shared inbox -->
		<section v-if="!isInbox" class="ms-box ms-solo">
			<header class="ms-thd">
				<span class="ms-av">{{ initial(thread.data?.inbox_name) }}</span>
				<div>
					<div class="ms-nm">{{ thread.data?.inbox_name }}</div>
					<div class="ms-sub">{{ __('The coaches answer here') }}</div>
				</div>
			</header>
			<div class="ms-body" ref="body">
				<p v-if="thread.data && !thread.data.messages.length" class="sb-quote ms-empty">
					{{ __('Write to the coaches. Only they read it.') }}
				</p>
				<div
					v-for="m in thread.data?.messages || []"
					:key="m.name"
					class="ms-bub"
					:class="m.from_staff ? 'is-them' : 'is-me'"
				>
					{{ m.content }}
					<small>{{ stamp(m) }}</small>
				</div>
			</div>
			<form class="ms-send" @submit.prevent="sendMine">
				<input v-model="text" :aria-label="__('Write a message')" :placeholder="__('Write a message')" />
				<button type="submit" class="ms-round" :aria-label="__('Send')" :disabled="!text.trim() || busy">
					<ArrowRight class="size-5" aria-hidden="true" />
				</button>
			</form>
		</section>

		<!-- The coaches: the shared inbox -->
		<section v-else class="ms-box ms-inbox">
			<div class="ms-list">
				<div class="ms-lhd">
					<h1 class="sb-cond">{{ __('Inbox') }}</h1>
					<button type="button" class="sb-pill sb-pill--block ms-new" @click="startNew">{{ __('New') }}</button>
				</div>
				<button
					v-for="t in inbox.data?.threads || []"
					:key="t.member"
					type="button"
					class="ms-cv"
					:class="{ 'is-on': !composing && selected === t.member }"
					@click="openThread(t.member)"
				>
					<span class="ms-av ms-av--soft">{{ initial(t.person.name) }}</span>
					<span class="ms-cv-text">
						<span class="ms-nm">{{ t.person.full_name || t.member }}</span>
						<span class="ms-pv">{{ t.preview }}</span>
					</span>
					<span v-if="t.unread" class="ms-dot" :aria-label="__('Unread')" />
				</button>
				<button
					v-for="b in inbox.data?.broadcasts || []"
					:key="b.broadcast"
					type="button"
					class="ms-cv"
					disabled
				>
					<span class="ms-av ms-av--soft">{{ __('All').charAt(0) }}</span>
					<span class="ms-cv-text">
						<span class="ms-nm">{{ __('All members') }} <span class="ms-all">{{ __('To everyone') }}</span></span>
						<span class="ms-pv">{{ b.content }}</span>
					</span>
				</button>
				<p v-if="inbox.data && !inbox.data.threads.length && !inbox.data.broadcasts.length" class="ms-empty-s">
					{{ __('No messages yet.') }}
				</p>
			</div>

			<form v-if="composing" class="ms-new-form" @submit.prevent="sendNew">
				<h2 class="sb-cond">{{ __('New message') }}</h2>
				<div class="ms-field">
					<span class="sb-label">{{ __('To') }}</span>
					<div class="ms-chips">
						<button
							v-for="c in communities"
							:key="c.name"
							type="button"
							class="ms-chip"
							:class="{ 'is-on': to === 'all' && batch === c.name }"
							@click="to = 'all'; batch = c.name"
						>
							{{ __('Everyone in {0}').format(c.title) }}
						</button>
						<button
							type="button"
							class="ms-chip"
							:class="{ 'is-on': to === 'one' }"
							@click="to = 'one'"
						>
							{{ __('One person') }}
						</button>
					</div>
				</div>
				<label v-if="to === 'one'" class="ms-field">
					<span class="sb-label">{{ __('Member') }}</span>
					<select v-model="member">
						<option value="" disabled>{{ __('Choose a member') }}</option>
						<option v-for="m in members.data || []" :key="m.member" :value="m.member">
							{{ m.member_name || m.member }}
						</option>
					</select>
				</label>
				<label class="ms-field">
					<span class="sb-label">{{ __('Message') }}</span>
					<textarea v-model="text" rows="6" :placeholder="__('Write the message')" />
				</label>
				<div class="ms-row">
					<span v-if="to === 'all'" class="ms-sub">{{ __('Also sent by email.') }}</span>
					<span class="ms-grow" />
					<button type="submit" class="sb-pill sb-pill--block" :disabled="!text.trim() || busy">
						{{ __('Send') }}
					</button>
				</div>
			</form>

			<div v-else-if="selected && staffThread.data" class="ms-thread">
				<header class="ms-thd">
					<span class="ms-av ms-av--soft">{{ initial(staffThread.data.person.name) }}</span>
					<div>
						<div class="ms-nm">{{ staffThread.data.person.full_name }}</div>
						<div class="ms-sub">{{ __('All the coaches see this conversation') }}</div>
					</div>
				</header>
				<div class="ms-body">
					<div
						v-for="m in staffThread.data.messages"
						:key="m.name"
						class="ms-bub"
						:class="m.from_staff ? 'is-me' : 'is-them'"
					>
						{{ m.content }}
						<small>{{ stamp(m) }}</small>
					</div>
				</div>
				<form class="ms-send" @submit.prevent="answer">
					<input v-model="text" :aria-label="__('Write an answer')" :placeholder="__('Write an answer')" />
					<button type="submit" class="ms-round" :aria-label="__('Send')" :disabled="!text.trim() || busy">
						<ArrowRight class="size-5" aria-hidden="true" />
					</button>
				</form>
			</div>
			<p v-else class="sb-quote ms-empty">{{ __('Choose a conversation.') }}</p>
		</section>
	</div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { call, createResource, toast, usePageMeta } from 'frappe-ui'
import { ArrowRight } from 'lucide-vue-next'
import { communityState } from '@/templates/community'

const props = defineProps<{ inboxView?: boolean }>()

const state = communityState()
const isInbox = computed(() => Boolean(props.inboxView && state.data?.inbox))
usePageMeta(() => ({ title: isInbox.value ? __('Inbox') : __('Messages') }))

const text = ref('')
const busy = ref(false)
const body = ref<HTMLElement | null>(null)

// ---------------------------------------------------------------- the member

const thread = createResource({
	url: 'lms.qernel_community.my_messages',
	auto: !props.inboxView,
	onSuccess: () => {
		state.reload()
		nextTick(() => body.value?.scrollTo({ top: body.value.scrollHeight }))
	},
})

const sendMine = async () => {
	if (!text.value.trim()) return
	busy.value = true
	try {
		await call('lms.qernel_community.send_message', { content: text.value })
		text.value = ''
		await thread.reload()
	} catch (e: any) {
		toast.error(e?.messages?.[0] || __('The message was not sent.'))
	} finally {
		busy.value = false
	}
}

// ---------------------------------------------------------------- the coaches

const inbox = createResource({ url: 'lms.qernel_community.inbox', auto: Boolean(props.inboxView) })
const selected = ref('')
const staffThread = createResource({
	url: 'lms.qernel_community.thread',
	makeParams: () => ({ member: selected.value }),
	onSuccess: () => {
		inbox.reload()
		state.reload()
	},
})
const openThread = (member: string) => {
	composing.value = false
	selected.value = member
	text.value = ''
	staffThread.reload()
}
const answer = async () => {
	if (!text.value.trim()) return
	busy.value = true
	try {
		await call('lms.qernel_community.send_message', { content: text.value, member: selected.value })
		text.value = ''
		await staffThread.reload()
	} finally {
		busy.value = false
	}
}

const communities = computed<any[]>(() => state.data?.communities || [])
const composing = ref(false)
const to = ref<'all' | 'one'>('all')
const batch = ref('')
const member = ref('')
watch(
	communities,
	(list) => {
		if (!batch.value && list.length) batch.value = list[0].name
	},
	{ immediate: true }
)
const members = createResource({
	url: 'frappe.client.get_list',
	makeParams: () => ({
		doctype: 'LMS Batch Enrollment',
		filters: { batch: batch.value },
		fields: ['member', 'member_name'],
		limit_page_length: 0,
	}),
})
watch([to, batch], () => {
	if (to.value === 'one' && batch.value) members.reload()
})
const startNew = () => {
	composing.value = true
	text.value = ''
}
const sendNew = async () => {
	busy.value = true
	try {
		if (to.value === 'all') {
			const res = await call('lms.qernel_community.send_to_all', { batch: batch.value, content: text.value })
			toast.success(__('Sent to {0} members.').format(res.sent))
		} else {
			if (!member.value) return
			await call('lms.qernel_community.send_message', { content: text.value, member: member.value })
			toast.success(__('Sent.'))
		}
		text.value = ''
		composing.value = false
		await inbox.reload()
	} catch (e: any) {
		toast.error(e?.messages?.[0] || __('The message was not sent.'))
	} finally {
		busy.value = false
	}
}

// ---------------------------------------------------------------- formatting

const initial = (name?: string) => (name || '?').trim().charAt(0).toUpperCase()
const pad = (n: number) => String(n).padStart(2, '0')
const stamp = (m: any) => {
	const d = new Date(String(m.creation).replace(' ', 'T'))
	const time = `${pad(d.getDate())}.${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
	const parts = [m.to_all ? __('To all members') : '', m.from_staff ? m.sender : '', time]
	return parts.filter(Boolean).join(' · ')
}
</script>

<style>
html[data-template='magasin-sondagsbilag'] .ms {
	padding: 8px 32px 32px;
}
.ms-box {
	box-shadow: inset 0 0 0 1.5px var(--sb-rule);
	min-height: 620px;
	display: flex;
	flex-direction: column;
}
.ms-solo {
	max-width: 860px;
	margin: 0 auto;
}
.ms-inbox {
	display: grid;
	grid-template-columns: 340px minmax(0, 1fr);
}
.ms-list {
	border-right: 1.5px solid var(--sb-rule);
	display: flex;
	flex-direction: column;
}
.ms-lhd {
	display: flex;
	align-items: center;
	justify-content: space-between;
	padding: 20px 22px;
	border-bottom: 1.5px solid var(--sb-rule);
}
.ms-lhd h1 {
	font-size: 44px;
	margin: 0;
}
.ms-new {
	min-height: 44px;
	padding: 0 18px;
}
.ms-cv {
	display: grid;
	grid-template-columns: 40px minmax(0, 1fr) auto;
	gap: 12px;
	padding: 16px 22px;
	border-bottom: 1px solid var(--sb-rule);
	align-items: center;
	text-align: left;
}
.ms-cv.is-on {
	background: var(--sb-tint);
}
.ms-cv:disabled {
	cursor: default;
}
.ms-cv-text {
	min-width: 0;
	display: flex;
	flex-direction: column;
	gap: 3px;
}
.ms-pv {
	font-size: 14px;
	color: var(--sb-ink-2);
	white-space: nowrap;
	overflow: hidden;
	text-overflow: ellipsis;
}
.ms-all {
	margin-left: 6px;
	font: 700 9px var(--q-font-body);
	letter-spacing: 0.12em;
	text-transform: uppercase;
	padding: 3px 7px;
	border-radius: 99px;
	background: var(--q-block);
	color: var(--q-on-block);
	vertical-align: 2px;
}
.ms-dot {
	width: 10px;
	height: 10px;
	border-radius: 50%;
	background: var(--q-block);
}
.ms-av {
	width: 40px;
	height: 40px;
	flex: none;
	border-radius: 50%;
	background: var(--q-block);
	color: var(--q-on-block);
	display: grid;
	place-items: center;
	font-weight: 800;
	font-size: 15px;
}
.ms-av--soft {
	background: var(--sb-tint);
	color: var(--q-accent);
}
.ms-nm {
	font-weight: 700;
	font-size: 17px;
}
.ms-sub {
	font-size: 14px;
	color: var(--sb-ink-2);
}
.ms-thread {
	display: flex;
	flex-direction: column;
	min-width: 0;
}
.ms-thd {
	display: flex;
	align-items: center;
	gap: 14px;
	padding: 18px 28px;
	border-bottom: 1.5px solid var(--sb-rule);
}
.ms-body {
	flex: 1;
	display: flex;
	flex-direction: column;
	gap: 14px;
	padding: 28px;
	overflow-y: auto;
	max-height: 60vh;
}
.ms-bub {
	max-width: 72%;
	padding: 14px 18px;
	font-size: 17px;
	line-height: 1.5;
	white-space: pre-line;
}
.ms-bub.is-them {
	background: var(--sb-tint);
	align-self: flex-start;
}
.ms-bub.is-me {
	background: var(--q-block);
	color: var(--q-on-block);
	align-self: flex-end;
}
.ms-bub small {
	display: block;
	font-size: 12px;
	opacity: 0.75;
	margin-top: 6px;
}
.ms-send {
	display: flex;
	gap: 12px;
	align-items: center;
	padding: 14px 20px 18px;
	border-top: 1.5px solid var(--sb-rule);
}
.ms-send input {
	flex: 1;
	min-height: 52px;
	padding: 0 20px;
	border-radius: 99px;
	border: 0;
	background: transparent;
	box-shadow: inset 0 0 0 1.5px var(--sb-rule);
	font-size: 16px;
	color: var(--sb-ink);
}
.ms-round {
	width: 52px;
	height: 52px;
	flex: none;
	border-radius: 50%;
	display: grid;
	place-items: center;
	background: var(--q-block);
	color: var(--q-on-block);
}
.ms-round:disabled {
	opacity: 0.5;
}
.ms-empty {
	font-size: 22px;
	color: var(--sb-ink-2);
	padding: 28px;
	margin: 0;
}
.ms-empty-s {
	padding: 20px 22px;
	color: var(--sb-ink-2);
}
.ms-new-form {
	padding: 28px 32px;
	display: flex;
	flex-direction: column;
	gap: 20px;
}
.ms-new-form h2 {
	font-size: 58px;
	margin: 0;
}
.ms-field {
	display: flex;
	flex-direction: column;
	gap: 8px;
}
.ms-field .sb-label {
	color: var(--sb-ink-2);
}
.ms-field select,
.ms-field textarea {
	border: 0;
	background: var(--sb-paper);
	box-shadow: inset 0 0 0 1.5px var(--sb-rule);
	padding: 14px 16px;
	font: 400 17px/1.5 var(--q-font-body);
	color: var(--sb-ink);
}
.ms-chips {
	display: flex;
	gap: 8px;
	flex-wrap: wrap;
}
.ms-chip {
	min-height: 44px;
	padding: 0 16px;
	border-radius: 99px;
	font: 700 12px var(--q-font-body);
	letter-spacing: 0.12em;
	text-transform: uppercase;
	color: var(--q-accent);
	box-shadow: inset 0 0 0 1.5px var(--q-accent);
}
.ms-chip.is-on {
	background: var(--q-block);
	color: var(--q-on-block);
	box-shadow: none;
}
.ms-row {
	display: flex;
	align-items: center;
	gap: 16px;
}
.ms-grow {
	flex: 1;
}
.ms-cv:focus-visible,
.ms-chip:focus-visible,
.ms-round:focus-visible {
	outline: 3px solid var(--q-accent);
	outline-offset: 3px;
}

@media (max-width: 860px) {
	html[data-template='magasin-sondagsbilag'] .ms {
		padding: 0;
	}
	.ms-box {
		box-shadow: none;
		min-height: calc(100dvh - 140px);
	}
	.ms-inbox {
		grid-template-columns: 1fr;
	}
	.ms-list {
		border-right: 0;
	}
	.ms-body {
		padding: 18px;
		max-height: none;
	}
	.ms-bub {
		max-width: 82%;
		font-size: 16px;
	}
	.ms-send {
		position: sticky;
		bottom: 0;
		background: var(--sb-page);
		padding: 10px 12px;
	}
	.ms-thd {
		padding: 12px 18px;
	}
	.ms-new-form {
		padding: 20px 18px;
	}
	.ms-new-form h2 {
		font-size: 44px;
	}
}
</style>
