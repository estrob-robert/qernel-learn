// Qernel Learn: whether the signed-in person has a community, and how many
// messages wait for them (lms/qernel_community.py, `unread`). One resource for
// the whole app, so the menu, the community page and the messages page agree.
import { createResource } from 'frappe-ui'

let resource: any = null

export function communityState() {
	if (!resource) {
		resource = createResource({
			url: 'lms.qernel_community.unread',
			cache: 'qernel-community',
			auto: true,
		})
	}
	return resource
}
