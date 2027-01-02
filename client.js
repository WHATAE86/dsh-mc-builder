/* MC Studio 1.0 — DSH Client half.
 * Registers a sidebar footer action that opens a native modal architecture workshop
 * in the frame-wide shell.overlay slot. All data comes from the Host bridge `call`.
 */
window.__ModuleLoader__.load({
  id: '@local/dsh-mc-builder',
  factory(require) {
    const React = require('react')
    const { useState, useEffect, useRef, useCallback, useMemo } = React
    const h = React.createElement

    const NS = 'mc-builder'
    const GITHUB_RE = /^https:\/\/github\.com\/[A-Za-z0-9._-]+\/[A-Za-z0-9._-]+\.git$/
    const CATEGORY_KEYS = [
      'buildings', 'stairs', 'entrances', 'roofs', 'towers', 'windows',
      'furniture', 'lighting', 'landscape', 'bridges', 'walls', 'decorations',
    ]
    const STATUS_KEYS = ['featured', 'verified', 'candidate', 'retired']
    const MODE_KEYS = ['ask', 'energy', 'standard', 'premium', 'master', 'custom']
    const REUSE_KEYS = ['mixed', 'reuse', 'original', 'specified']
    const SELECTION_KEYS = ['auto', 'manual']
    const TEAM_LIMITS = { planners:1, designers:4, integrators:3, reviewers:3 }

    const DEFAULT_SETTINGS = {
      mode: 'ask',
      reuse: 'mixed',
      selection: 'auto',
      maxAgents: 6,
      variants: 3,
      retries: 1,
      research: true,
      extract: true,
      independentReview: true,
      split: true,
      memory: true,
      github: 'https://github.com/WHATAE86/mc-building-library.git',
      selected: [],
      customTeam: {},
    }

    const DICT = {
      zh: {
        'app.title': '子午建筑工坊',
        'app.subtitle': '参数化构件库 · 多智能体设计工作室',
        'trigger': '建筑工坊',
        'trigger.aria': '打开子午建筑工坊',
        'tab.library': '构件库',
        'tab.libraries': '库管理',
        'tab.sync': '同步与备份',
        'tab.settings': '设置',
        'common.refresh': '刷新',
        'common.close': '关闭',
        'common.cancel': '取消',
        'common.confirm': '确认',
        'common.save': '保存',
        'common.loading': '读取中…',
        'common.empty': '暂无内容',
        'common.all': '全部',
        'common.search': '检索构件名称、标签或说明…',
        'common.pathHint': '粘贴电脑上的完整路径',
        'common.urlHint': '仅支持 https://github.com/owner/name.git',
        'common.yes': '是',
        'common.no': '否',
        'common.count': '{count} 件',
        'common.page': '第 {page} / {total} 页',
        'common.prev': '上一页',
        'common.next': '下一页',
        'common.writable': '可写',
        'common.readonly': '只读',
        'common.none': '未选择',
        'common.apply': '执行',
        'common.error': '操作失败',
        'common.done': '已完成',
        'cat.buildings': '建筑',
        'cat.stairs': '楼梯',
        'cat.entrances': '入口',
        'cat.roofs': '屋顶',
        'cat.towers': '塔楼',
        'cat.windows': '窗',
        'cat.furniture': '家具',
        'cat.lighting': '照明',
        'cat.landscape': '景观',
        'cat.bridges': '桥梁',
        'cat.walls': '墙体',
        'cat.decorations': '装饰',
        'status.featured': '精选',
        'status.verified': '已验证',
        'status.candidate': '候选',
        'status.retired': '已停用',
        'mode.ask': '询问',
        'mode.energy': '节能',
        'mode.standard': '标准',
        'mode.premium': '精致',
        'mode.master': '大师',
        'mode.custom': '自定义',
        'reuse.mixed': '混合复用',
        'reuse.reuse': '优先复用',
        'reuse.original': '原创优先',
        'reuse.specified': '指定构件',
        'selection.auto': '自动评选',
        'selection.manual': '人工评选',
        'lib.active': '当前库',
        'lib.all': '全部库',
        'lib.target': '复制到哪个库',
        'lib.filter': '筛选库',
        'lib.count': '构件 {count} 件',
        'lib.version': '版本 {version}',
        'lib.empty': '尚未挂载任何构件库',
        'lib.add': '导入已有构件库',
        'lib.unmount': '断开此库',
        'lib.create': '新建本地库',
        'lib.newName': '库名，例如：我的中式庭院',
        'lib.createHint': '只填名称即可创建空库。保存在这台电脑，不需要 GitHub，也不会自动生成建筑。',
        'lib.next': '建好后点新库的「添加构件」，再点卡片上的「复制入库」。原件保留；候选要先在详情中审核为「已验证」。',
        'lib.fill': '添加构件',
        'lib.browse': '查看构件',
        'lib.importHint': '整库 ZIP 无需解压，导入为独立副本。选择文件夹则直接使用原目录，修改也会写回。',
        'lib.importExample': '示例：D:\\建筑\\子午建筑库.zip。不要把项目生成的候选包当成整库导入。',
        'lib.local': '仅本机',
        'lib.linked': '已关联 Git 仓库',
        'lib.personal': '内置私有库',
        'counts.all': '全部 {count}',
        'counts.featured': '精选 {count}',
        'counts.candidate': '候选 {count}',
        'item.use': '选用',
        'item.used': '已选用',
        'item.favorite': '收藏',
        'item.favorited': '已收藏',
        'item.detail': '详情',
        'item.review': '审核',
        'item.promote': '复制入库',
        'item.promoteHint': '复制到选定的库，保留原件，不上传 GitHub',
        'item.dataVersion': '数据版本 {min}–{max}',
        'item.noPreview': '暂无缩略图',
        'detail.title': '构件详情',
        'detail.recipe': '配方',
        'detail.noRecipe': '无配方数据',
        'detail.tags': '标签',
        'detail.library': '所属库',
        'detail.id': '标识',
        'detail.category': '类别',
        'detail.status': '状态',
        'detail.version': '版本',
        'detail.loading': '读取构件详情…',
        'review.title': '审核构件',
        'review.message': '确认将 {id} 的状态变更为 {status}？此操作会同步更新索引。',
        'promote.title': '复制到另一个库',
        'promote.message': '将「{id}」从「{library}」复制到「{target}」？保留原件，不上传 GitHub。',
        'promote.noTarget': '请先选择一个可写的目标库',
        'remove.title': '断开此库',
        'remove.message': '不再使用「{library}」？不会删除文件。以后可在库管理中重新导入原目录。',
        'publish.title': '发布到 GitHub',
        'publish.message': '确认将 {library} 发布到 {url}？本机已删除或停用的构件也会从远端移除。',
        'trash.tab': '回收站',
        'trash.delete': '删除',
        'trash.title': '删除这个构件？',
        'trash.confirm': '移入回收站',
        'trash.message': '将「{name}」（{id}）从「{library}」移到本机回收站，同时取消收藏和选用。已生成的投影不受影响。',
        'trash.remote': '可从回收站恢复。现在不会修改 GitHub；手动发布该库时才会同步删除。',
        'trash.connect': '前往库管理重新连接',
        'trash.restore': '恢复',
        'trash.restoreTitle': '恢复这个构件？',
        'trash.restoreMessage': '将「{name}」（{id}）放回「{library}」，保留原审核状态和收藏，不自动选用。',
        'trash.empty': '回收站是空的',
        'trash.hint': '这里只保存本机删除的构件。点「恢复」可放回原库，不会覆盖同编号构件。',
        'trash.offline': '请先连接原库',
        'restore.title': '恢复历史版本',
        'restore.message': '确认将库 {library} 恢复到 {revision}？不会丢失本地用户工作。',
        'confirm.danger': '请核对名称和操作范围后再确认。',
        'sync.import': '导入 ZIP / 目录',
        'sync.importPath': '整库 ZIP 或库文件夹的完整路径',
        'sync.collect': '收集到待审核区',
        'sync.collectPath': '候选 ZIP 或所在成品文件夹的完整路径',
        'sync.export': '导出备份',
        'sync.exportPath': '保存到新文件（含 .zip 后缀）',
        'sync.check': '检查更新',
        'sync.clone': '下载并导入',
        'sync.pull': '更新本地库',
        'sync.publish': '上传到 GitHub',
        'sync.history': '查看历史',
        'sync.restore': '恢复该版本',
        'sync.revisions': '版本历史',
        'sync.noRevisions': '暂无历史版本',
        'sync.repo': 'GitHub 仓库地址',
        'sync.library': '选择要备份或同步的库',
        'sync.hosted': '首次换机：填写已有数据的仓库地址，点「下载并导入」。需要 Git；已有相同库时无需重复下载。',
        'sync.guide': '只想开始建造？这里可以跳过。换机可用 ZIP 或 GitHub；新建库和导入整库请去「库管理」。',
        'sync.backup': '本地备份',
        'sync.backupHint': '只导出已验证和精选构件及预览，不含待审核、回收站和个人设置。换机后在「库管理」导入。',
        'sync.ready': '共 {count} 件，可导出 {ready} 件',
        'sync.choose': '请先选库。只做本地备份不需要联网。',
        'sync.newParts': '从建筑成品收集新构件',
        'sync.collectHint': '① 打开「设置 → 构件提炼」。成品通过验收且有合适零件时，项目里才会生成「候选构件.zip」。② 在电脑上右键该文件 → 复制文件地址，粘贴到下方，不用解压。',
        'sync.reviewHint': '③ 收集后只进入本机个人候选库。点「查看待审核构件」→「详情」→ 把状态改为「已验证」。想分类保存，再选目标库并点「复制入库」。不上传、不自动选用。',
        'sync.collectExample': '也可粘贴只含一个候选包的文件夹路径。整库 ZIP 走「库管理」，这里不能直接导入投影。',
        'sync.review': '查看待审核构件',
        'sync.download': '从 GitHub 下载',
        'sync.linkHelp': '本地库不能直接上传。要跨设备使用它，可先导出 ZIP；要同步，请选择从 GitHub 下载的库。',
        'sync.updateHint': '检查只读。更新会下载新版本；有本地冲突时停止。历史恢复只更改本机。',
        'sync.uploadHint': '仅有仓库写入权限时使用。上传已审核构件，也会同步删除；发布前请先导出备份。',
        'sync.current': '本地已同步到最新版本，远端 {count} 件。',
        'sync.localEdits': '本机有尚未上传的改动，远端 {count} 件。请先导出备份，再决定是否上传。',
        'settings.discard': '放弃未保存的设置？',
        'settings.discardHint': '点「取消」可返回工坊，在设置页保存后再关闭。',
        'settings.discardButton': '放弃更改并关闭',
        'sync.changed': '远端版本与本地不同，共 {count} 件。请先备份再更新。',
        'sync.linkedUrl': '此库实际同步地址（只读）',
        'sync.saved': '本地库已更新。',
        'sync.sent': '已上传到当前库关联的 GitHub 仓库。',
        'sync.same': '没有需要同步的变化。',
        'sync.reverted': '本机已恢复到所选版本，GitHub 未改变。',
        'sync.invalidUrl': '仓库地址需符合 https://github.com/owner/name.git',
        'settings.modeTitle': '运行模式',
        'settings.modeHint': '想单独调设计、融合或验收人数？选「自定义」。多人和返工通常会消耗更多 Token。',
        'settings.reuseTitle': '复用策略',
        'settings.reuseHint': '决定建筑零件从哪里来，不改变团队人数。',
        'help.ask': '每次开工前再选模式。下方对照表按当前人数和方案上限计算。',
        'help.energy': '主管独立建造，不派其他 AI。适合小屋、试做和节省用量。',
        'help.standard': '只做一稿，最多 3 人。适合日常建筑，人数足够时可另请 AI 验收。',
        'help.premium': '最多 6 人。适合大型建筑群，可比较不同草模，再择优融合。',
        'help.master': '最多 8 人、4 稿。适合重点项目；人数仍受右侧上限约束。',
        'help.custom': '主管固定 1 人，其他角色按下方人数派发。不会自动减员，也不用把名额用满。',
        'team.title': '自定义分工',
        'team.planners': '场地规划', 'team.designers': '方案设计', 'team.integrators': '独立融合', 'team.reviewers': '独立验收',
        'job.planners': '0–1 人，核对地形、留白和动线。0 人时由主管负责。',
        'job.designers': '每人设计 1 份草模，最多 4 稿。全部设为 0 时由主管单建。',
        'job.integrators': '0–3 人，分别比较构图、通行、细节。过半才采用，平票由你选；0 人由主管统筹。',
        'job.reviewers': '0–3 人，独立检查观感、通行和室内。全部通过才算通过；0 人由主管复核。',
        'team.count': '已分配 {used} / {limit} 人（含主管 1 人）',
        'team.excess': '超出 {n} 人。请减少人数或提高「最多智能体」，最多共 8 人。',
        'team.needDraft': '团队至少要有 1 名设计师。只用主管时请将四项都设为 0。',
        'team.needTwo': '独立融合需要至少 2 名设计师；只有一稿时请把融合人数设为 0。',
        'team.reset': '按上限重新分配', 'team.adjust': '请调整自定义人数',
        'team.budgetHint': '人数上限含主管。自定义时「方案数量」和「独立验收」改由分工表控制，其他模式的设置保留。返工 0–3 轮，0 为不自动返工。',
        'team.counts': '规划 {p} · 设计 {d} · 融合 {i} · 验收 {r}',
        'help.mixed': '有合适的就用，没有就原创。通常不必手动选用。',
        'help.reuse': '先找兼容构件，尽量减少重复设计。没有合适的再原创。',
        'help.original': '从头设计，不调用已有构件。收藏和选用清单不会丢失。',
        'help.specified': '只从已选用清单取现成构件。收藏不等于选用。',
        'help.noneSelected': '还没有选用构件。请先到「构件库」点卡片上的「选用」。',
        'help.auto': '由 AI 对照需求选方案，你仍需确认开工。',
        'help.manual': '先看同视角草模，再由你决定采用哪一稿。多稿对比请选精致或大师。',
        'help.numbers': '人数 1–8（含主管）；草模 1–4 稿；返工 0–3 轮，0 表示不自动返工。席位不足会减少稿数或取消独立验收。',
        'help.research': '允许联网查建筑参考。关闭后仅用本地知识和你提供的资料。',
        'help.extract': '验收后在项目中生成候选包。有合适的小件才会生成，不自动入库。',
        'help.independentReview': '安排未参与设计的 AI 看图复核。需要额外席位和用量；关闭不影响程序检查。',
        'help.split': '任一边超过 512 格或非空气方块超过 150 万时另存分区。关闭仍交付完整投影。',
        'help.memory': '在本机记录简短风格，减少重复。关闭不删除过去的记录。',
        'help.github': '只用于预填下载地址。保存设置不会建仓、上传或改绑本地库。',
        'help.preview': '按当前设置预计',
        'help.team': '{people} 人 · {drafts} 稿',
        'help.reviewOn': '独立验收',
        'help.reviewOff': '主管复核',
        'help.fusion': '独立融合',
        'help.save': '保存后，在新建的「建筑生成」会话里描述建筑。这里不会直接开工。',
        'settings.selectionTitle': '评选方式',
        'settings.maxAgents': '最多智能体',
        'settings.variants': '方案数量',
        'settings.retries': '返工次数',
        'settings.switches': '流程开关',
        'settings.research': '资料检索',
        'settings.extract': '构件提炼',
        'settings.independentReview': '独立验收',
        'settings.split': '自动分区（完整版始终保留）',
        'settings.memory': '工作记忆',
        'settings.github': '默认 GitHub 仓库',
        'settings.selected': '已选用构件',
        'settings.selectedEmpty': '尚未选用构件',
        'settings.removeSelected': '取消选用',
        'settings.save': '保存设置',
        'settings.unsaved': '有未保存的更改',
        'brief.title': '本次建造需求',
        'brief.toggle': '建造需求',
        'brief.label': '描述本次要建造的内容',
        'brief.placeholder': '例如：建造一座带拱廊、螺旋楼梯与玻璃温室的三层山地图书馆…',
        'brief.copy': '复制建造需求',
        'brief.copied': '建造需求已复制到剪贴板',
        'brief.copyFailed': '复制失败，请手动选择文本复制',
        'brief.selected': '已选用构件',
        'brief.none': '（无）',
        'brief.mode': '模式',
        'brief.reuse': '复用策略',
        'brief.variants': '方案数',
        'toast.done': '{action} 已完成',
        'toast.error': '错误：{message}',
        'bridge.error': '桥接尚未就绪：{message}',
      },
      en: {
        'app.title': 'Meridian Atelier',
        'app.subtitle': 'Parametric component library · Multi-agent design studio',
        'trigger': 'MC Studio',
        'trigger.aria': 'Open Meridian Atelier',
        'tab.library': 'Library',
        'tab.libraries': 'Repositories',
        'tab.sync': 'Sync & Backup',
        'tab.settings': 'Settings',
        'common.refresh': 'Refresh',
        'common.close': 'Close',
        'common.cancel': 'Cancel',
        'common.confirm': 'Confirm',
        'common.save': 'Save',
        'common.loading': 'Loading…',
        'common.empty': 'Nothing here',
        'common.all': 'All',
        'common.search': 'Search name, tag, or description…',
        'common.pathHint': 'Enter an absolute host path, not a browser file name',
        'common.urlHint': 'Only https://github.com/owner/name.git is accepted',
        'common.yes': 'Yes',
        'common.no': 'No',
        'common.count': '{count} items',
        'common.page': 'Page {page} / {total}',
        'common.prev': 'Previous',
        'common.next': 'Next',
        'common.writable': 'Writable',
        'common.readonly': 'Read-only',
        'common.none': 'None',
        'common.apply': 'Run',
        'common.error': 'Action failed',
        'common.done': 'Done',
        'cat.buildings': 'Buildings',
        'cat.stairs': 'Stairs',
        'cat.entrances': 'Entrances',
        'cat.roofs': 'Roofs',
        'cat.towers': 'Towers',
        'cat.windows': 'Windows',
        'cat.furniture': 'Furniture',
        'cat.lighting': 'Lighting',
        'cat.landscape': 'Landscape',
        'cat.bridges': 'Bridges',
        'cat.walls': 'Walls',
        'cat.decorations': 'Decorations',
        'status.featured': 'Featured',
        'status.verified': 'Verified',
        'status.candidate': 'Candidate',
        'status.retired': 'Retired',
        'mode.ask': 'Ask',
        'mode.energy': 'Energy',
        'mode.standard': 'Standard',
        'mode.premium': 'Premium',
        'mode.master': 'Master',
        'mode.custom': 'Custom',
        'reuse.mixed': 'Mixed reuse',
        'reuse.reuse': 'Reuse first',
        'reuse.original': 'Original first',
        'reuse.specified': 'Specified only',
        'selection.auto': 'Auto review',
        'selection.manual': 'Manual review',
        'lib.active': 'Active library',
        'lib.all': 'All libraries',
        'lib.target': 'Copy destination',
        'lib.filter': 'Library filter',
        'lib.count': '{count} components',
        'lib.version': 'Version {version}',
        'lib.empty': 'No component library mounted yet',
        'lib.add': 'Import an existing library',
        'lib.create': 'Create local library',
        'lib.newName': 'Library name, e.g. My gardens',
        'lib.createHint': 'Create an empty library by name on this computer. No GitHub account or generation needed.',
        'lib.next': 'Click Add parts, then Copy on a card. Originals stay in place. Verify candidates in Details first.',
        'lib.fill': 'Add parts',
        'lib.browse': 'Browse',
        'lib.importHint': 'Import a ZIP as a separate copy. Folders are used in place, including edits.',
        'lib.importExample': 'Example: D:\\Builds\\Library.zip. For project candidates, use Sync & Backup.',
        'lib.local': 'Local only',
        'lib.linked': 'Git repository',
        'lib.unmount': 'Unmount',
        'lib.personal': 'Internal private library',
        'counts.all': 'All {count}',
        'counts.featured': 'Featured {count}',
        'counts.candidate': 'Candidate {count}',
        'item.use': 'Use',
        'item.used': 'Used',
        'item.favorite': 'Favorite',
        'item.favorited': 'Favorited',
        'item.detail': 'Details',
        'item.review': 'Review',
        'item.promote': 'Copy',
        'item.promoteHint': 'Copy into another library. No upload.',
        'item.dataVersion': 'Data version {min}–{max}',
        'item.noPreview': 'No preview',
        'detail.title': 'Component details',
        'detail.recipe': 'Recipe',
        'detail.noRecipe': 'No recipe data',
        'detail.tags': 'Tags',
        'detail.library': 'Library',
        'detail.id': 'Identifier',
        'detail.category': 'Category',
        'detail.status': 'Status',
        'detail.version': 'Version',
        'detail.loading': 'Loading component details…',
        'review.title': 'Review component',
        'review.message': 'Change status of {id} to {status}? The index will be updated.',
        'promote.title': 'Copy to another library',
        'promote.message': 'Copy {id} from {library} to {target}? Keeps the original; no upload.',
        'promote.noTarget': 'Choose a writable target library first',
        'remove.title': 'Unmount library',
        'remove.message': 'Unmount {library} from the workspace? Files on disk are kept.',
        'publish.title': 'Publish to GitHub',
        'publish.message': 'Publish {library} to {url}? Locally deleted or retired items will also be removed from the remote library.',
        'trash.tab': 'Recycle bin',
        'trash.delete': 'Delete',
        'trash.title': 'Delete this component?',
        'trash.confirm': 'Move to bin',
        'trash.message': 'Move “{name}” ({id}) from “{library}” to the local recycle bin and clear its favorite and selection? Existing schematics are unaffected.',
        'trash.remote': 'You can restore this item from the bin. GitHub changes only when you manually publish the library.',
        'trash.connect': 'Reconnect in Libraries',
        'trash.restore': 'Restore',
        'trash.restoreTitle': 'Restore this component?',
        'trash.restoreMessage': 'Return “{name}” ({id}) to “{library}” with its original status and favorite, without selecting it?',
        'trash.empty': 'The recycle bin is empty',
        'trash.hint': 'Deleted components stay on this device. Restore to the original library without overwriting matching IDs.',
        'trash.offline': 'Reconnect original library',
        'restore.title': 'Restore revision',
        'restore.message': 'Restore {library} to {revision}? Local user work is preserved.',
        'confirm.danger': 'Check the name and scope before confirming.',
        'sync.import': 'Import ZIP / directory',
        'sync.importPath': 'Absolute host path to ZIP or directory',
        'sync.collect': 'Collect delivery candidates',
        'sync.collectPath': 'Full path to the candidate ZIP or its output folder',
        'sync.export': 'Export ZIP',
        'sync.exportPath': 'Absolute host path for output ZIP',
        'sync.check': 'Check remote',
        'sync.clone': 'Download and import',
        'sync.pull': 'Update local library',
        'sync.publish': 'Upload to GitHub',
        'sync.history': 'History',
        'sync.restore': 'Restore revision',
        'sync.revisions': 'Revision history',
        'sync.noRevisions': 'No revisions yet',
        'sync.repo': 'GitHub repository URL',
        'sync.library': 'Target library',
        'sync.hosted': 'Enter an existing repository URL on a new computer. Requires Git. Only download once.',
        'sync.guide': 'Optional. Use ZIP or GitHub for transfers. Create or import an entire library in Libraries.',
        'sync.backup': 'Local backup',
        'sync.backupHint': 'Only verified and featured parts and previews. No candidates, trash or settings. Import from Libraries.',
        'sync.ready': '{ready} of {count} eligible for export',
        'sync.choose': 'Select a library first. Local backup works offline.',
        'sync.newParts': 'Collect parts from a finished build',
        'sync.collectHint': '1. Enable extraction. A passed build with suitable parts can produce a candidate ZIP. 2. Copy and paste its file path below. Do not unzip.',
        'sync.reviewHint': '3. Review candidates → Details → Verified. Choose a destination to copy the part. No automatic upload or selection.',
        'sync.collectExample': 'A folder with exactly one candidate ZIP also works. Import full libraries in Libraries; schematics are not candidate packs.',
        'sync.review': 'Review candidates',
        'sync.download': 'Download from GitHub',
        'sync.linkHelp': 'Use ZIP to transfer a local library. For sync, select a GitHub library.',
        'sync.updateHint': 'Check is read-only. Update downloads changes and stops on conflicts. Restore changes this computer only.',
        'sync.uploadHint': 'Write access required. Publishes reviewed parts and removals. Back up first.',
        'sync.current': 'Up to date. Remote: {count} components.',
        'sync.localEdits': 'Unpublished local changes. Remote: {count} parts. Export a backup before deciding to upload.',
        'settings.discard': 'Discard unsaved settings?',
        'settings.discardHint': 'Cancel to go back and save your settings first.',
        'settings.discardButton': 'Discard and close',
        'sync.changed': 'Different remote revision ({count} components). Back up first.',
        'sync.linkedUrl': 'Linked sync address (read-only)',
        'sync.saved': 'Local library updated.',
        'sync.sent': 'Published to the linked GitHub repository.',
        'sync.same': 'Nothing to synchronize.',
        'sync.reverted': 'Restored locally. GitHub was not changed.',
        'sync.invalidUrl': 'Expected https://github.com/owner/name.git',
        'settings.modeTitle': 'Operating mode',
        'settings.modeHint': 'Choose Custom to set design, integration and review counts individually. More agents and rework cost extra tokens.',
        'settings.reuseTitle': 'Reuse strategy',
        'settings.reuseHint': 'Independent of mode; controls component reuse',
        'help.ask': 'Decide per project. Compare plans under your current limits below.',
        'help.energy': 'One lead, no delegation. For small builds and lower usage.',
        'help.standard': 'One draft and up to three agents for daily builds.',
        'help.premium': 'Up to six agents comparing and combining complex designs.',
        'help.master': 'Up to eight agents and four drafts, subject to your limits.',
        'help.custom': 'One lead is fixed. Allocate other roles below. No automatic reductions or need to use every slot.',
        'team.title': 'Custom assignments',
        'team.planners': 'Site planning', 'team.designers': 'Designers', 'team.integrators': 'Integration', 'team.reviewers': 'Reviewers',
        'job.planners': '0–1 checks terrain and paths. The lead handles this at zero.',
        'job.designers': 'One draft each, up to four. Set all four roles to zero for solo.',
        'job.integrators': '0–3 compare form, routes and details. Strict majority or you decide. Zero delegates to the lead.',
        'job.reviewers': '0–3 independent checks. All must pass. At zero the lead reviews.',
        'team.count': '{used} / {limit} agents including the lead',
        'team.excess': 'Over by {n}. Reduce assignments or raise the limit (max 8).',
        'team.needDraft': 'Teams need at least one designer. Set all roles to zero for solo.',
        'team.needTwo': 'Use at least two designers for integration, or set integrators to zero.',
        'team.reset': 'Reallocate automatically', 'team.adjust': 'Adjust custom team size',
        'team.budgetHint': 'The limit includes the lead. Custom assignments replace the draft count and review switch here. Other modes keep their settings. Rework: 0–3 rounds; zero turns it off.',
        'team.counts': 'Plan {p} · Design {d} · Merge {i} · Review {r}',
        'help.mixed': 'Reuse suitable parts and design the rest. No manual selection required.',
        'help.reuse': 'Look for compatible parts first; design new ones as needed.',
        'help.original': 'Design from scratch without library components.',
        'help.specified': 'Only use selected components. Favorites do not count.',
        'help.noneSelected': 'Click Use on a component card first.',
        'help.auto': 'AI picks a proposal after you approve the project.',
        'help.manual': 'Pick from previews. Use Premium or Master for multiple drafts.',
        'help.numbers': '1–8 agents including lead, 1–4 drafts, 0–3 rework rounds. Zero disables automatic rework. Limited seats may reduce drafts or review.',
        'help.research': 'Search online for references. Otherwise use local knowledge and provided material.',
        'help.extract': 'Save a candidate ZIP when suitable parts are found. No automatic import.',
        'help.independentReview': 'Uses an extra agent and tokens. Automated checks always run.',
        'help.split': 'Save sections above 512 blocks on an axis or 1.5M non-air blocks. Keeps the full build.',
        'help.memory': 'Local style notes encourage variety. Turning off does not erase history.',
        'help.github': 'Prefills the download URL. No upload, creation or relinking.',
        'help.preview': 'Estimated team',
        'help.team': '{people} agents · {drafts} drafts',
        'help.reviewOn': 'Independent review',
        'help.reviewOff': 'Lead review',
        'help.fusion': 'Integrator',
        'help.save': 'Save, then describe the project in a new building session. Saving does not start a build.',
        'settings.selectionTitle': 'Selection',
        'settings.maxAgents': 'Max agents',
        'settings.variants': 'Variants',
        'settings.retries': 'Reworks',
        'settings.switches': 'Workflow switches',
        'settings.research': 'Research',
        'settings.extract': 'Component extraction',
        'settings.independentReview': 'Independent review',
        'settings.split': 'Auto partition (full build is always kept)',
        'settings.memory': 'Working memory',
        'settings.github': 'Default GitHub repository',
        'settings.selected': 'Selected components',
        'settings.selectedEmpty': 'No components selected',
        'settings.removeSelected': 'Deselect',
        'settings.save': 'Save settings',
        'settings.unsaved': 'Unsaved changes',
        'brief.title': 'Build brief',
        'brief.toggle': 'Build brief',
        'brief.label': 'Describe what to build this time',
        'brief.placeholder': 'e.g. A three-storey hillside library with arcades, a spiral stair, and a glass conservatory…',
        'brief.copy': 'Copy build brief',
        'brief.copied': 'Build brief copied to clipboard',
        'brief.copyFailed': 'Copy failed; please select and copy manually',
        'brief.selected': 'Selected components',
        'brief.none': '(none)',
        'brief.mode': 'Mode',
        'brief.reuse': 'Reuse',
        'brief.variants': 'Variants',
        'toast.done': '{action} completed',
        'toast.error': 'Error: {message}',
        'bridge.error': 'Bridge not ready: {message}',
      },
    }

    const CSS = `
.mcb-foot{position:relative;flex:1 1 auto;min-width:0;display:flex;align-items:center;height:42px;margin:8px 0 0}
.mcb-foot.mcb-rail{width:36px;height:36px;margin:0;justify-content:center}
.mcb-trigger{display:inline-flex;align-items:center;gap:8px;width:calc(100% + 4px);height:42px;margin:0 -2px;padding:0 10px;border:0;border-radius:12px;background:transparent;color:var(--dsw-alias-label-primary);font-family:inherit;font-size:14px;line-height:1;cursor:pointer;overflow:hidden;transition:background .15s ease,color .15s ease}
.mcb-trigger:hover,.mcb-trigger[data-active]{background:var(--dsw-alias-interactive-bg-hover)}
.mcb-trigger:focus-visible{outline:2px solid var(--dsw-alias-brand-primary);outline-offset:-2px}
.mcb-trigger.mcb-rail{justify-content:center;width:36px;height:36px;padding:0;border-radius:50%;corner-shape:round}
.mcb-trigger .mcb-triggerText{flex:1;min-width:0;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mcb-trigger .mcb-triggerGlyph{display:inline-flex;flex:none;color:var(--dsw-alias-brand-primary)}
.mcb-trigger.mcb-rail .mcb-triggerGlyph{font-size:18px}
.mcb-dialog{position:fixed;inset:0;width:min(1220px,96vw);height:min(860px,92vh);max-width:96vw;max-height:92vh;margin:auto;padding:0;border:1px solid var(--dsw-alias-border-l1);border-radius:16px;background:var(--dsw-alias-bg-overlay);color:var(--dsw-alias-label-primary);box-shadow:var(--dsw-elevation-prominent);font-family:inherit;overflow:hidden}
.mcb-dialog::backdrop{background:color-mix(in srgb,var(--dsw-alias-bg-base) 74%,transparent);backdrop-filter:blur(6px)}
.mcb-dialog:focus{outline:none}
.mcb-shell{display:flex;flex-direction:column;width:100%;height:100%;min-height:0;background:linear-gradient(180deg,var(--dsw-alias-bg-layer-1),var(--dsw-alias-bg-overlay))}
.mcb-header{flex:none;display:flex;align-items:center;gap:14px;padding:16px 20px 12px;border-bottom:1px solid var(--dsw-alias-border-l1)}
.mcb-brand{display:flex;align-items:center;gap:11px;min-width:0}
.mcb-brandMark{display:grid;place-items:center;width:40px;height:40px;flex:none;border:1px solid var(--dsw-alias-border-l2);border-radius:11px;background:linear-gradient(145deg,color-mix(in srgb,var(--dsw-alias-brand-primary) 22%,var(--dsw-alias-bg-layer-2)),var(--dsw-alias-bg-layer-2));color:var(--dsw-alias-brand-primary)}
.mcb-brandText{min-width:0}
.mcb-title{margin:0;font-size:16px;font-weight:650;letter-spacing:.2px;line-height:1.25}
.mcb-subtitle{margin:2px 0 0;color:var(--dsw-alias-label-secondary);font-size:11.5px;line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mcb-headerActions{display:flex;align-items:center;gap:8px;margin-left:auto;flex:none}
.mcb-chip{display:inline-flex;align-items:center;gap:6px;padding:4px 9px;border:1px solid var(--dsw-alias-border-l1);border-radius:999px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);font-size:11.5px;white-space:nowrap}
.mcb-chip strong{color:var(--dsw-alias-label-primary);font-variant-numeric:tabular-nums}
.mcb-tabs{flex:none;display:flex;align-items:center;gap:4px;padding:0 20px;border-bottom:1px solid var(--dsw-alias-border-l1);overflow-x:auto}
.mcb-tab{display:inline-flex;align-items:center;gap:7px;padding:10px 13px;border:0;border-bottom:2px solid transparent;background:transparent;color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:13px;font-weight:500;cursor:pointer;white-space:nowrap}
.mcb-tab:hover{color:var(--dsw-alias-label-primary)}
.mcb-tab[data-active]{color:var(--dsw-alias-brand-primary);border-bottom-color:var(--dsw-alias-brand-primary)}
.mcb-body{flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden}
.mcb-toast{display:flex;align-items:center;gap:8px;margin:10px 20px 0;padding:9px 12px;border:1px solid var(--dsw-alias-border-l1);border-radius:10px;background:var(--dsw-alias-bg-layer-2);font-size:12.5px;line-height:1.4}
.mcb-toast[data-tone=error]{border-color:var(--dsw-alias-state-error-primary);color:var(--dsw-alias-state-error-primary)}
.mcb-toast[data-tone=success]{border-color:var(--dsw-alias-state-success-primary);color:var(--dsw-alias-state-success-primary)}
.mcb-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:31px;padding:5px 11px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-primary);font-family:inherit;font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;transition:background .15s,border-color .15s,transform .1s}
.mcb-btn:hover:not(:disabled){border-color:var(--dsw-alias-border-l2);background:var(--dsw-alias-interactive-bg-hover)}
.mcb-btn:active:not(:disabled){transform:translateY(1px)}
.mcb-btn:disabled{opacity:.48;cursor:not-allowed}
.mcb-btn[data-variant=primary]{border-color:transparent;background:var(--dsw-alias-brand-primary);color:var(--dsw-alias-bg-base)}
.mcb-btn[data-variant=ghost]{border-color:transparent;background:transparent}
.mcb-btn[data-variant=danger]{border-color:var(--dsw-alias-state-error-primary);color:var(--dsw-alias-state-error-primary)}
.mcb-btn[data-active]{border-color:var(--dsw-alias-brand-primary);color:var(--dsw-alias-brand-primary)}
.mcb-btn.mcb-sm{min-height:26px;padding:3px 8px;font-size:11.5px;border-radius:7px}
.mcb-btn.mcb-iconBtn{width:31px;min-height:31px;padding:0}
.mcb-input,.mcb-select,.mcb-textarea{width:100%;box-sizing:border-box;padding:7px 10px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-primary);font-family:inherit;font-size:12.5px;line-height:1.45;outline:none}
.mcb-input:focus,.mcb-select:focus,.mcb-textarea:focus{border-color:var(--dsw-alias-brand-primary)}
.mcb-input::placeholder,.mcb-textarea::placeholder{color:var(--dsw-alias-label-secondary)}
.mcb-textarea{min-height:96px;resize:vertical}
.mcb-label{display:block;margin:0 0 5px;color:var(--dsw-alias-label-secondary);font-size:11.5px;font-weight:500}
.mcb-hint{margin:3px 0 0;color:var(--dsw-alias-label-secondary);font-size:12px;line-height:1.55;overflow-wrap:anywhere}
.mcb-note{margin:0;padding:10px 12px;font-size:12px;line-height:1.6;background:var(--dsw-alias-bg-layer-2);border-radius:9px;overflow-wrap:anywhere}
.mcb-estimate{display:flex;justify-content:space-between;gap:8px;font-size:12px;line-height:1.6;padding:6px 0;border-bottom:1px solid var(--dsw-alias-border-l1)}
.mcb-estimate strong{flex-shrink:0}
.mcb-estimate span{text-align:right;color:var(--dsw-alias-label-secondary)}
.mcb-assignment{display:grid;grid-template-columns:minmax(0,1fr) 84px;gap:12px;align-items:center;padding:9px 0;border-bottom:1px solid var(--dsw-alias-border-l1);font-size:13px}
.mcb-budget{display:flex;gap:5px;margin:10px 0}
.mcb-budget i{flex:1;height:6px;background:var(--dsw-alias-border-l1);border-radius:4px}
.mcb-budget i[data-used]{background:var(--dsw-alias-brand-primary)}
.mcb-assignmentError{color:var(--dsw-alias-state-error-primary);font-size:12px;line-height:1.55;margin:6px 0}
.mcb-saveBar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex:none;padding:12px 20px;border-top:1px solid var(--dsw-alias-border-l1);background:var(--dsw-alias-bg-layer-1)}
.mcb-stack{display:flex;flex-direction:column;gap:12px;min-width:0}
.mcb-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.mcb-scroll{flex:1;min-height:0;overflow:auto;padding:0 20px 20px}
:is(.mcb-scroll,.mcb-grid,.mcb-settingsGrid,.mcb-filterRail,.mcb-confirm)::-webkit-scrollbar{width:8px;height:8px}
:is(.mcb-scroll,.mcb-grid,.mcb-settingsGrid,.mcb-filterRail,.mcb-confirm)::-webkit-scrollbar-thumb{background:var(--dsw-alias-border-l2);border-radius:8px}
.mcb-sectionTitle{margin:0 0 10px;font-size:12.5px;font-weight:600;color:var(--dsw-alias-label-primary);letter-spacing:.3px;text-transform:uppercase}
.mcb-sectionHint{margin:-5px 0 12px;color:var(--dsw-alias-label-secondary);font-size:11.5px}
.mcb-panel{padding:14px;border:1px solid var(--dsw-alias-border-l1);border-radius:12px;background:var(--dsw-alias-bg-layer-1)}
.mcb-libraryView{display:flex;flex:1;min-height:0}
.mcb-filterRail{flex:none;width:212px;display:flex;flex-direction:column;gap:14px;padding:16px 14px 20px 20px;border-right:1px solid var(--dsw-alias-border-l1);overflow:auto}
.mcb-catList{display:flex;flex-direction:column;gap:3px}
.mcb-catBtn{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:6px 9px;border:0;border-radius:8px;background:transparent;color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:12.5px;text-align:left;cursor:pointer}
.mcb-catBtn:hover{background:var(--dsw-alias-interactive-bg-hover);color:var(--dsw-alias-label-primary)}
.mcb-catBtn[data-active]{background:var(--dsw-alias-brand-primary);color:var(--dsw-alias-bg-base);font-weight:600}
.mcb-mainCol{flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;overflow:hidden}
.mcb-toolbar{flex:none;display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:14px 20px 12px;border-bottom:1px solid var(--dsw-alias-border-l1)}
.mcb-search{flex:1;min-width:180px;max-width:340px}
.mcb-selectWrap{min-width:146px;max-width:220px}
.mcb-counts{display:flex;align-items:center;gap:6px;margin-left:auto;flex-wrap:wrap}
.mcb-grid{flex:1;min-height:0;overflow-y:auto;overscroll-behavior:contain;scrollbar-gutter:stable;display:grid;grid-auto-rows:max-content;grid-template-columns:repeat(auto-fill,minmax(202px,1fr));gap:13px;align-content:start;padding:16px 20px}
.mcb-card{display:flex;flex-direction:column;min-width:0;border:1px solid var(--dsw-alias-border-l1);border-radius:12px;background:var(--dsw-alias-bg-layer-1);overflow:hidden;transition:border-color .15s,transform .15s,box-shadow .15s}
.mcb-card:hover{border-color:var(--dsw-alias-brand-primary);box-shadow:var(--dsw-elevation-prominent);transform:translateY(-1px)}
.mcb-card[data-selected]{border-color:var(--dsw-alias-brand-primary)}
.mcb-thumb{position:relative;display:grid;place-items:center;height:126px;background:linear-gradient(145deg,var(--dsw-alias-bg-layer-2),var(--dsw-alias-bg-base));border-bottom:1px solid var(--dsw-alias-border-l1);overflow:hidden}
.mcb-thumb img{width:100%;height:100%;object-fit:contain;display:block}
.mcb-thumbGrid{position:absolute;inset:0;background-image:linear-gradient(var(--dsw-alias-border-l1) 1px,transparent 1px),linear-gradient(90deg,var(--dsw-alias-border-l1) 1px,transparent 1px);background-size:18px 18px;opacity:.55}
.mcb-thumbPlaceholder{position:relative;display:flex;flex-direction:column;align-items:center;gap:5px;color:var(--dsw-alias-label-secondary)}
.mcb-thumbPlaceholder strong{font-size:12px;letter-spacing:.4px;color:var(--dsw-alias-label-secondary)}
.mcb-thumbBadges{position:absolute;top:7px;left:7px;right:7px;display:flex;align-items:center;gap:5px;flex-wrap:wrap}
.mcb-badge{display:inline-flex;align-items:center;gap:4px;padding:2px 7px;border:1px solid var(--dsw-alias-border-l1);border-radius:6px;background:var(--dsw-alias-bg-overlay);color:var(--dsw-alias-label-secondary);font-size:10.5px;line-height:1.4;white-space:nowrap}
.mcb-badge[data-status=featured]{color:var(--dsw-alias-state-warn-primary);border-color:var(--dsw-alias-state-warn-primary)}
.mcb-badge[data-status=verified]{color:var(--dsw-alias-state-success-primary);border-color:var(--dsw-alias-state-success-primary)}
.mcb-badge[data-status=candidate]{color:var(--dsw-alias-brand-primary);border-color:var(--dsw-alias-brand-primary)}
.mcb-badge[data-status=retired]{color:var(--dsw-alias-state-error-primary);border-color:var(--dsw-alias-state-error-primary)}
.mcb-cardBody{display:flex;flex:1;flex-direction:column;gap:5px;padding:10px 11px 9px;min-width:0}
.mcb-cardTitle{margin:0;font-size:13px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mcb-cardMeta{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:var(--dsw-alias-label-secondary);font-size:10.5px}
.mcb-cardDesc{margin:0;color:var(--dsw-alias-label-secondary);font-size:11.5px;line-height:1.45;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.mcb-tags{display:flex;gap:4px;flex-wrap:wrap}
.mcb-tag{padding:1px 6px;border-radius:5px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);font-size:10px}
.mcb-cardActions{display:flex;align-items:center;gap:5px;flex-wrap:wrap;padding:8px 10px 10px;border-top:1px solid var(--dsw-alias-border-l1)}
.mcb-cardActions .mcb-btn{flex:1}
.mcb-cardActions .mcb-btn.mcb-delete{flex:0 0 auto;padding:3px 6px}
.mcb-pagination{flex:none;display:flex;align-items:center;justify-content:center;gap:10px;padding:10px 20px 14px;border-top:1px solid var(--dsw-alias-border-l1);color:var(--dsw-alias-label-secondary);font-size:12px}
.mcb-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;min-height:180px;padding:28px;color:var(--dsw-alias-label-secondary);font-size:13px;text-align:center}
.mcb-libList{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(320px,100%),1fr));gap:12px;align-content:start;padding:16px 0}
.mcb-libCard{display:flex;flex-direction:column;gap:9px;padding:14px;border:1px solid var(--dsw-alias-border-l1);border-radius:12px;background:var(--dsw-alias-bg-layer-1)}
.mcb-libHead{display:flex;align-items:flex-start;gap:10px}
.mcb-libTitle{margin:0;font-size:14px;font-weight:650}
.mcb-libRoot{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;color:var(--dsw-alias-label-secondary);word-break:break-all}
.mcb-formGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:14px;align-content:start;align-items:start;padding:16px 0}
.mcb-formCard{min-width:0;display:flex;flex-direction:column;gap:11px;padding:16px;border:1px solid var(--dsw-alias-border-l1);border-radius:12px;background:var(--dsw-alias-bg-layer-1)}
.mcb-formCard h3{margin:0;font-size:13.5px;font-weight:650}
.mcb-inlineForm{display:flex;gap:7px;align-items:flex-end;flex-wrap:wrap}
.mcb-inlineForm>div{flex:1;min-width:170px}
.mcb-revList{display:flex;flex-direction:column;gap:6px;max-height:220px;overflow:auto;padding:6px;border:1px solid var(--dsw-alias-border-l1);border-radius:9px;background:var(--dsw-alias-bg-base)}
.mcb-revRow{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 8px;border-radius:7px;background:var(--dsw-alias-bg-layer-1)}
.mcb-revId{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;color:var(--dsw-alias-label-primary)}
.mcb-revTitle{font-size:11.5px;color:var(--dsw-alias-label-secondary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mcb-settingsGrid{flex:1;min-height:0;overflow:auto;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:14px;align-items:start;align-content:start;padding:16px 20px}
.mcb-choiceGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:7px}
.mcb-choice{padding:8px 10px;border:1px solid var(--dsw-alias-border-l1);border-radius:9px;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:12px;text-align:left;cursor:pointer}
.mcb-choice:hover{color:var(--dsw-alias-label-primary)}
.mcb-choice[data-active]{border-color:var(--dsw-alias-brand-primary);background:color-mix(in srgb,var(--dsw-alias-brand-primary) 14%,var(--dsw-alias-bg-base));color:var(--dsw-alias-label-primary);font-weight:600}
.mcb-numRow{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}
.mcb-switchRow{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--dsw-alias-border-l1);font-size:12.5px}
.mcb-switchRow:last-child{border-bottom:0}
.mcb-switch{position:relative;flex:none;width:34px;height:19px;padding:0;border:1px solid var(--dsw-alias-border-l2);border-radius:999px;background:var(--dsw-alias-bg-base);cursor:pointer;transition:background .15s}
.mcb-switch[aria-checked=true]{background:var(--dsw-alias-brand-primary);border-color:var(--dsw-alias-brand-primary)}
.mcb-switch::after{position:absolute;top:2px;left:2px;width:13px;height:13px;border-radius:50%;background:var(--dsw-alias-label-primary);content:'';transition:transform .15s}
.mcb-switch[aria-checked=true]::after{transform:translateX(15px);background:var(--dsw-alias-bg-base)}
.mcb-selectedList{display:flex;flex-direction:column;gap:5px;max-height:160px;overflow:auto}
.mcb-selectedRow{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 8px;border:1px solid var(--dsw-alias-border-l1);border-radius:7px;background:var(--dsw-alias-bg-base);font-size:11.5px}
.mcb-code{margin:0;padding:10px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-primary);font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;line-height:1.5;overflow:auto;max-height:220px;white-space:pre-wrap;word-break:break-word}
.mcb-detailBackdrop{position:fixed;inset:0;z-index:5;display:flex;align-items:center;justify-content:center;padding:20px;background:color-mix(in srgb,var(--dsw-alias-bg-base) 58%,transparent)}
.mcb-detail{display:flex;flex-direction:column;width:min(640px,100%);max-height:88%;border:1px solid var(--dsw-alias-border-l2);border-radius:14px;background:var(--dsw-alias-bg-overlay);overflow:hidden;box-shadow:var(--dsw-elevation-prominent)}
.mcb-detailHead{display:flex;align-items:center;gap:10px;padding:13px 16px;border-bottom:1px solid var(--dsw-alias-border-l1)}
.mcb-detailBody{display:flex;flex-direction:column;gap:13px;padding:16px;overflow:auto}
.mcb-detailTop{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap}
.mcb-detailThumb{flex:none;width:168px;height:144px;border:1px solid var(--dsw-alias-border-l1);border-radius:10px;overflow:hidden;display:grid;place-items:center;background:var(--dsw-alias-bg-base)}
.mcb-detailThumb img{width:100%;height:100%;object-fit:contain}
.mcb-detailMeta{flex:1;min-width:190px;display:flex;flex-direction:column;gap:6px}
.mcb-kv{display:flex;justify-content:space-between;gap:12px;font-size:12px}
.mcb-kv span:first-child{color:var(--dsw-alias-label-secondary)}
.mcb-kv span:last-child{color:var(--dsw-alias-label-primary);text-align:right;word-break:break-all}
.mcb-confirm::backdrop{background:color-mix(in srgb,var(--dsw-alias-bg-base) 65%,transparent)}
.mcb-confirm{margin:auto;width:min(420px,90vw);box-sizing:border-box;max-height:90vh;overflow:auto;overflow-wrap:anywhere;color:var(--dsw-alias-label-primary);padding:18px;border:1px solid var(--dsw-alias-border-l2);border-radius:13px;background:var(--dsw-alias-bg-overlay);box-shadow:var(--dsw-elevation-prominent)}
.mcb-confirm h3{margin:0 0 8px;font-size:15px}
.mcb-confirm p{margin:0 0 14px;color:var(--dsw-alias-label-secondary);font-size:12.5px;line-height:1.55}
.mcb-brief{margin:10px 20px 0;padding:11px 13px;border:1px solid var(--dsw-alias-border-l1);border-radius:10px;background:var(--dsw-alias-bg-layer-2)}
@media (max-width: 860px){
  .mcb-dialog{width:100vw;height:96vh;max-width:100vw;max-height:96vh;border-radius:0}
  .mcb-filterRail{width:164px;padding:12px 10px 16px 12px}
  .mcb-grid{grid-template-columns:repeat(auto-fill,minmax(168px,1fr));padding:12px}
  .mcb-toolbar,.mcb-header,.mcb-tabs{padding-left:12px;padding-right:12px}
  .mcb-subtitle{display:none}
}
@media (max-width: 620px){
  .mcb-libraryView{flex-direction:column}
  .mcb-filterRail{box-sizing:border-box;max-height:22vh;width:100%;border-right:0;border-bottom:1px solid var(--dsw-alias-border-l1)}
  .mcb-catList{flex-direction:row;flex-wrap:wrap}
  .mcb-catBtn{width:auto}
  .mcb-grid{grid-template-columns:1fr}
  .mcb-headerActions .mcb-chip{display:none}
}
`

    function icon(name, size) {
      const s = size || 15
      const paths = {
        blueprint: ['M4 4h16v16H4z', 'M4 9h16', 'M9 4v16', 'M13 13h4v4h-4z'],
        search: ['M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z', 'M21 21l-4.35-4.35'],
        refresh: ['M21 12a9 9 0 1 1-2.64-6.36', 'M21 3v6h-6'],
        close: ['M18 6 6 18', 'M6 6l12 12'],
        star: ['M12 3l2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z'],
        check: ['M20 6 9 17l-5-5'],
        plus: ['M12 5v14', 'M5 12h14'],
        eye: ['M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7z', 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z'],
        shield: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'],
        folder: ['M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'],
        sync: ['M17 2l4 4-4 4', 'M3 11V9a4 4 0 0 1 4-4h14', 'M7 22l-4-4 4-4', 'M21 13v2a4 4 0 0 1-4 4H3'],
        gear: ['M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z', 'M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1-2 2-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21h-3v-.1a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1-2-2 .1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3v-3h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1 2-2 .1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V3h3v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1 2 2-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H21v3h-.1a1.6 1.6 0 0 0-1.5 1z'],
        copy: ['M8 8h12v12H8z', 'M16 8V4H4v12h4'],
        clock: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z', 'M12 7v5l3 2'],
        upload: ['M12 16V3', 'M7 8l5-5 5 5', 'M4 16v4h16v-4'],
        download: ['M12 3v13', 'M7 11l5 5 5-5', 'M4 16v4h16v-4'],
        trash: ['M4 7h16', 'M9 7V4h6v3', 'M6 7l1 13h10l1-13'],
        arrowUp: ['M12 19V5', 'M6 11l6-6 6 6'],
      }
      return h('svg', {
        viewBox: '0 0 24 24', width: s, height: s, fill: 'none', stroke: 'currentColor',
        strokeWidth: 1.7, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true,
      }, ...(paths[name] || paths.blueprint).map((d, i) => h('path', { key: i, d })))
    }

    function formatVars(text, vars) {
      if (!vars) return text
      return String(text).replace(/\{(\w+)\}/g, (_, key) => (
        vars[key] === undefined || vars[key] === null ? '' : String(vars[key])
      ))
    }

    const uiStore = {
      open: false,
      listeners: new Set(),
      getSnapshot() { return this.open },
      setOpen(value) {
        if (this.open === value) return
        this.open = value
        this.listeners.forEach(fn => fn(this.open))
      },
      subscribe(fn) {
        this.listeners.add(fn)
        return () => { this.listeners.delete(fn) }
      },
    }

    return {
      inject: ['slots', 'locale', 'connection'],
      apply(ctx) {
        // Remote-only loopback studio: never expose the entry on remote clients.
        if (ctx.connection && ctx.connection.isLoopback === false) return

        async function call(action, payload = {}) {
          const result = await ctx.connection.rpc.call('/mc-builder', 'studio', { action, payload })
          if (!result.ok) throw new Error(result.error.message)
          return result.value
        }

        if (ctx.locale && typeof ctx.locale.register === 'function') {
          ctx.effect(() => ctx.locale.register(NS, DICT), 'mc-builder: locale')
        }

        function localeId() {
          const snap = ctx.locale && typeof ctx.locale.getLocale === 'function'
            ? ctx.locale.getLocale()
            : null
          return snap && (snap.active || snap.locale || snap.id || '')
        }
        function isEnglish() {
          return /^en\b/i.test(String(localeId()))
        }
        function fallbackT(key, vars) {
          const source = (isEnglish() ? DICT.en : DICT.zh)[key] || DICT.en[key] || key
          return formatVars(source, vars)
        }
        function makeT(props) {
          return props && typeof props.t === 'function' ? props.t : fallbackT
        }
        function useOpenState() {
          const [open, setLocal] = useState(() => uiStore.getSnapshot())
          useEffect(() => {
            setLocal(uiStore.getSnapshot())
            return uiStore.subscribe(setLocal)
          }, [])
          return [open, useCallback(value => uiStore.setOpen(value), [])]
        }
        function normalizeSettings(input) {
          return Object.assign({}, DEFAULT_SETTINGS, input || {}, {
            selected: Array.isArray(input && input.selected) ? input.selected.slice() : [],
          })
        }
        function validUrl(url) {
          return GITHUB_RE.test(String(url || '').trim())
        }
        function labelOf(t, key) {
          const translated = t(key)
          return !translated || translated === key || translated === `${NS}.${key}` ? fallbackT(key) : translated
        }

        function FooterAction(props) {
          const [open] = useOpenState()
          const wide = props.wide !== false
          const t = makeT(props)
          return h('div', { className: `mcb-foot${wide ? '' : ' mcb-rail'}` },
            h('style', null, CSS),
            h('button', {
              type: 'button',
              className: `mcb-trigger${wide ? '' : ' mcb-rail'}`,
              'data-active': open || undefined,
              'aria-label': labelOf(t, 'trigger.aria'),
              'aria-expanded': open,
              title: labelOf(t, 'trigger.aria'),
              onClick: () => uiStore.setOpen(!uiStore.getSnapshot()),
            },
              h('span', { className: 'mcb-triggerGlyph' }, icon('blueprint', wide ? 16 : 18)),
              wide && h('span', { className: 'mcb-triggerText' }, labelOf(t, 'trigger')),
            ),
          )
        }

        function StudioDialog(props) {
          const [open, setOpen] = useOpenState()
          const dialogRef = useRef(null)
          const requestClose = useRef(null)
          useEffect(() => {
            const el = dialogRef.current
            if (!el) return
            if (open && !el.open) {
              if (typeof el.showModal === 'function') el.showModal()
              else el.setAttribute('open', '')
            } else if (!open && el.open && typeof el.close === 'function') {
              el.close()
            }
          }, [open])
          if (!open) return null
          const t = makeT(props)
          return h('dialog', {
            ref: dialogRef,
            className: 'mcb-dialog',
            'aria-label': labelOf(t, 'app.title'),
            onCancel: (event) => { event.preventDefault(); requestClose.current?.() },
            onClick: (event) => { if (event.target === dialogRef.current) requestClose.current?.() },
          },
            h('style', null, CSS),
            h(Studio, Object.assign({}, props, { t, requestClose, close: () => setOpen(false) })),
          )
        }

        function Studio(props) {
          const { t, close } = props
          const [tab, setTab] = useState('library')
          const [data, setData] = useState(null)
          const [loading, setLoading] = useState(true)
          const [loadError, setLoadError] = useState('')
          const [filters, setFilters] = useState({ query: '', category: '', status: '', library: '' })
          const [page, setPage] = useState(0)
          const [pageSize] = useState(24)
          const [debouncedQuery, setDebouncedQuery] = useState('')
          const requestSeq = useRef(0)
          const [settingsDraft, setSettingsDraft] = useState(null)
          const [settingsDirty, setSettingsDirty] = useState(false)
          const settingsDirtyRef = useRef(false)
          const [detail, setDetail] = useState(null)
          const [busy, setBusy] = useState('')
          const [toast, setToast] = useState(null)
          const [confirm, setConfirm] = useState(null)
          function closeWorkshop() {
            if (detail) { setDetail(null); return }
            if (!settingsDirtyRef.current) { close(); return }
            confirmAction({title:labelOf(t,'settings.discard'),message:labelOf(t,'settings.discardHint'),
              danger:true,button:labelOf(t,'settings.discardButton'),run:close})
          }
          useEffect(() => {
            props.requestClose.current = closeWorkshop
            return () => { props.requestClose.current = null }
          })
          const confirmRef = useRef(null)
          useEffect(() => {
            const dialog = confirmRef.current
            if (confirm && dialog && !dialog.open) dialog.showModal()
            return () => { if (dialog?.open) dialog.close() }
          }, [confirm])
          const [history, setHistory] = useState(null)
          const [syncLibrary, setSyncLibrary] = useState('')
          const [remote, setRemote] = useState(null)
          const [newName, setNewName] = useState('')
          const [estimate, setEstimate] = useState(null)
          const [estimateError, setEstimateError] = useState('')
          const [targetLibrary, setTargetLibrary] = useState('meridian')
          const [brief, setBrief] = useState('')
          const [showBrief, setShowBrief] = useState(false)
          const [paths, setPaths] = useState({
            import: '', collect: '', export: '', repoUrl: null,
          })
          const toastTimer = useRef(null)

          const notify = useCallback((text, tone) => {
            setToast({ text, tone: tone || 'success' })
            if (toastTimer.current) clearTimeout(toastTimer.current)
            toastTimer.current = setTimeout(() => setToast(null), 4600)
          }, [])
          useEffect(() => () => { if (toastTimer.current) clearTimeout(toastTimer.current) }, [])

          useEffect(() => {
            const timer = setTimeout(() => setDebouncedQuery(filters.query.trim()), 220)
            return () => clearTimeout(timer)
          }, [filters.query])

          const requestKey = JSON.stringify([
            debouncedQuery, filters.category, filters.library, filters.status, filters.favorite, page,
          ])

          const refresh = useCallback(async () => {
            const seq = ++requestSeq.current
            setLoading(true)
            setLoadError('')
            try {
              const result = await call('state', {
                query: debouncedQuery,
                category: filters.category,
                library: filters.library,
                status: filters.status,
                favorite: !!filters.favorite,
                offset: page * pageSize,
                limit: pageSize,
              })
              if (seq !== requestSeq.current) return
              setData(result || {})
              if (!settingsDirtyRef.current) {
                setSettingsDraft(normalizeSettings(result && result.settings))
              } else {
                setSettingsDraft(prev => ({ ...prev, selected: result.settings.selected }))
              }
              const libs = (result && result.libraries) || []
              setTargetLibrary(prev => {
                if (prev && prev !== 'personal' && libs.some(lib => lib.id === prev && lib.writable)) return prev
                const meridian = libs.find(lib => lib.id === 'meridian' && lib.writable)
                if (meridian) return meridian.id
                const first = libs.find(lib => lib.writable && lib.id !== 'personal')
                return first ? first.id : ''
              })
            } catch (error) {
              if (seq !== requestSeq.current) return
              setLoadError(error && error.message ? error.message : String(error))
            } finally {
              if (seq === requestSeq.current) setLoading(false)
            }
          }, [requestKey, debouncedQuery, filters.category, filters.library, filters.status, filters.favorite, page, pageSize])

          useEffect(() => { void refresh() }, [refresh])

          const settings = settingsDraft || normalizeSettings(data && data.settings)
          const custom = settings.mode === 'custom'
          const allocation = settings.customTeam || {}
          const automatic = !Object.keys(allocation).length
          const assigned = automatic ? estimate?.find(row => row.mode === 'custom')?.team : allocation
          const used = assigned ? 1 + Object.values(assigned).reduce((a,b)=>a+b,0) : 0
          const teamError = !custom || !assigned ? '' : used > settings.maxAgents
            ? formatVars(labelOf(t,'team.excess'), {n:used-settings.maxAgents})
            : !assigned.designers && used>1 ? labelOf(t,'team.needDraft')
              : assigned.integrators && assigned.designers<2 ? labelOf(t,'team.needTwo') : ''
          const teamText = team => formatVars(labelOf(t,'team.counts'), {
            p:team.planners, d:team.designers, i:team.integrators, r:team.reviewers,
          })
          const savedRepo = data?.settings?.github ?? DEFAULT_SETTINGS.github
          const repoUrl = (paths.repoUrl ?? savedRepo).trim()
          const teamInput = JSON.stringify({ mode: settings.mode, maxAgents: settings.maxAgents, customTeam:allocation,
            variants: settings.variants, independentReview: settings.independentReview })
          useEffect(() => {
            if (tab !== 'settings' || !data || teamError) return
            let active = true
            setEstimate(null)
            setEstimateError('')
            const timer = setTimeout(async () => {
              try {
                const rows = await call('estimate', { settings: JSON.parse(teamInput) })
                if (active) setEstimate(rows)
              } catch (error) { if (active) setEstimateError(error.message || String(error)) }
            }, 180)
            return () => { active = false; clearTimeout(timer) }
          }, [tab, teamInput, !!data, teamError])
          const libraries = (data && data.libraries) || []
          const trash = data?.trash || []
          const syncTarget = libraries.find(lib => lib.id === syncLibrary)
          const canSync = !!syncTarget?.synced && syncLibrary !== 'personal'
          const remoteUrl = remote?.root === syncTarget?.root ? remote?.url : null
          useEffect(() => {
            let active = true
            setRemote(null)
            if (canSync && tab === 'sync') {
              call('remote', {library:syncLibrary}).then(
                r => { if (active) setRemote({root:syncTarget.root, url:r.url}) },
                err => { if (active) setRemote({root:syncTarget.root, error:err.message}) },
              )
            }
            return () => { active = false }
          }, [tab,canSync,syncLibrary,syncTarget?.root])
          const help = (key, strong = false) => h('p', { className: strong ? 'mcb-note' : 'mcb-hint' }, labelOf(t, key))
          function browse(library = '', status = '') {
            setFilters({query:'', category:'', favorite:false, library, status})
            setDebouncedQuery(''); setPage(0); setTab('library')
          }
          function fillLibrary(id) { setTargetLibrary(id); browse() }
          function createLibrary() {
            void execute(labelOf(t, 'lib.create'), () => call('create', { name: newName.trim() }), {
              after: result => { setNewName(''); setTargetLibrary(result.library) },
            })
          }
          useEffect(() => {
            if (syncLibrary && !syncTarget) { setSyncLibrary(''); setHistory(null) }
            if (filters.library && data && !libraries.some(lib => lib.id === filters.library)) updateFilter('library', '')
          }, [data, filters.library, syncLibrary])
          const promoteTargets = libraries.filter(lib => lib.writable && lib.id !== 'personal')
          const items = (data && data.items) || []
          const total = typeof (data && data.total) === 'number' ? data.total : items.length
          const counts = (data && data.counts) || { all: total, featured: 0, candidate: 0 }
          const categories = (data && data.categories && data.categories.length)
            ? data.categories
            : CATEGORY_KEYS
          const selectedKeys = useMemo(() => {
            const keys = new Set(Array.isArray(settings.selected) ? settings.selected : [])
            items.forEach(item => { if (item.selected) keys.add(`${item.library}:${item.id}`) })
            return keys
          }, [settings.selected, items])

          const totalPages = Math.max(1, Math.ceil(total / pageSize))
          const safePage = Math.min(page, totalPages - 1)
          const visible = items
          useEffect(() => {
            if (page > totalPages - 1) setPage(totalPages - 1)
          }, [page, totalPages])

          function updateFilter(key, value) {
            setFilters(prev => Object.assign({}, prev, { [key]: value }))
            setPage(0)
          }
          function setPath(key, value) {
            setPaths(prev => Object.assign({}, prev, { [key]: value }))
          }
          function patchSettings(partial) {
            settingsDirtyRef.current = true
            setSettingsDirty(true)
            setSettingsDraft(prev => Object.assign({}, normalizeSettings(prev || (data && data.settings)), partial))
          }

          const execute = useCallback(async (name, fn, options) => {
            if (options && options.confirm) {
              setConfirm({
                title: options.confirm.title,
                message: options.confirm.message,
                danger: options.confirm.danger,
                run: () => execute(name, fn),
              })
              return
            }
            setBusy(name)
            try {
              const result = await fn()
              if (options?.success) notify(options.success(result), 'success')
              else if (result && result.message) notify(result.message, 'success')
              else notify(formatVars(labelOf(t, 'toast.done'), { action: name }), 'success')
              if (options && options.after) await options.after(result)
              if (detail) setDetail(null)
              await refresh()
            } catch (error) {
              const message = error && error.message ? error.message : String(error)
              notify(formatVars(labelOf(t, 'toast.error'), { message }), 'error')
            } finally {
              setBusy('')
            }
          }, [notify, refresh, t, detail])

          function openDetail(item) {
            setDetail({ loading: true, error: '', item })
            void (async () => {
              try {
                const full = await call('detail', { library: item.library, id: item.id })
                setDetail(prev => prev?.item === item ? { loading: false, error: '', item: Object.assign({}, item, full || {}) } : prev)
              } catch (error) {
                setDetail(prev => prev?.item === item ? {
                  loading: false,
                  error: error && error.message ? error.message : String(error),
                  item,
                } : prev)
              }
            })()
          }

          function confirmAction(spec) {
            setConfirm(spec)
          }
          function runConfirm() {
            const job = confirm
            setConfirm(null)
            if (job && typeof job.run === 'function') void job.run()
          }

          function doFavorite(item) {
            void execute(labelOf(t, 'item.favorite'), () => call('favorite', { library: item.library, id: item.id }))
          }
          function doUse(item) {
            void execute(labelOf(t, 'item.use'), () => call('use', { library: item.library, id: item.id }))
          }
          function recycleButton(item, restoring = false, compact = false) {
            const lib = libraries.find(entry => entry.id === item.library)
            if (!restoring && !lib?.writable) return null
            const action = restoring ? 'undelete' : 'delete'
            const label = labelOf(t, restoring ? 'trash.restore' : 'trash.delete')
            const target = { library: lib?.name || item.library, name: item.name, id: item.id }
            const disconnected = restoring && !item.connected
            const unavailable = disconnected || !lib?.writable
            return h('button', {
              type: 'button', className: `mcb-btn mcb-sm${compact ? ' mcb-delete' : ''}`, 'data-variant': restoring ? 'primary' : 'danger',
              title: `${label} · ${item.name}`,
              'aria-label': `${label} · ${item.name}`, disabled: !!busy || unavailable || (!restoring && !item.revision),
              onClick: () => confirmAction({
                title: labelOf(t, restoring ? 'trash.restoreTitle' : 'trash.title'),
                message: formatVars(labelOf(t, restoring ? 'trash.restoreMessage' : 'trash.message'), target)
                  + (!restoring ? ' ' + labelOf(t, 'trash.remote') : ''),
                danger: !restoring, button: restoring ? label : labelOf(t, 'trash.confirm'),
                run: () => execute(label, () => call(action, {
                  library: item.library, id: item.id, revision: item.revision, token: item.token, confirmed: true,
                })),
              }),
            }, icon(restoring ? 'refresh' : 'trash', 13), compact ? null : disconnected ? labelOf(t, 'trash.offline')
              : unavailable ? labelOf(t, 'common.readonly') : label)
          }
          function doReview(item, status) {
            confirmAction({
              title: labelOf(t, 'review.title'),
              message: formatVars(labelOf(t, 'review.message'), { id: item.id, status: labelOf(t, `status.${status}`) }),
              danger: true,
              run: () => execute(labelOf(t, 'item.review'), () => call('review', {
                library: item.library, id: item.id, status,
              })),
            })
          }
          function doPromote(item) {
            if (!targetLibrary || targetLibrary === 'personal'
              || (item.status !== 'featured' && item.status !== 'verified')) {
              notify(labelOf(t, 'promote.noTarget'), 'error')
              return
            }
            confirmAction({
              title: labelOf(t, 'promote.title'),
              message: formatVars(labelOf(t, 'promote.message'), {
                id: item.name, library: libraries.find(x => x.id === item.library)?.name || item.library,
                target: libraries.find(x => x.id === targetLibrary)?.name || targetLibrary,
              }),
              danger: false,
              run: () => execute(labelOf(t, 'item.promote'), () => call('promote', {
                library: item.library, id: item.id, target: targetLibrary,
              })),
            })
          }
          function doSaveSettings() {
            void execute(labelOf(t, 'settings.save'), () => call('settings', { settings }), {
              after: () => {
                settingsDirtyRef.current = false
                setSettingsDirty(false)
              },
            })
          }
          function doCopyBrief() {
            if (teamError) { notify(teamError,'error'); return }
            const chosen = Array.from(selectedKeys).sort()
            const lines = [
              (brief || '').trim(),
              `${labelOf(t, 'brief.mode')}: ${labelOf(t, `mode.${settings.mode}`)}`,
              `${labelOf(t, 'brief.reuse')}: ${labelOf(t, `reuse.${settings.reuse}`)}`,
              custom && assigned ? teamText(assigned) : `${labelOf(t, 'brief.variants')}: ${settings.variants}`,
              `${labelOf(t, 'brief.selected')}: ${chosen.length ? chosen.join(', ') : labelOf(t, 'brief.none')}`,
            ]
            const text = lines.filter(Boolean).join('\n')
            const done = () => notify(labelOf(t, 'brief.copied'), 'success')
            const fail = () => notify(labelOf(t, 'brief.copyFailed'), 'error')
            if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
              navigator.clipboard.writeText(text).then(done, fail)
            } else {
              fail()
            }
          }
          async function doHistory(library) {
            setSyncLibrary(library)
            setTab('sync')
            setHistory(null)
            setBusy(labelOf(t, 'sync.history'))
            try {
              const result = await call('history', { library })
              setHistory({ library, revisions: (result && result.revisions) || [] })
            } catch (error) {
              notify(formatVars(labelOf(t, 'toast.error'), {
                message: error && error.message ? error.message : String(error),
              }), 'error')
            } finally {
              setBusy('')
            }
          }

          const tabs = [
            { id: 'library', label: labelOf(t, 'tab.library'), icon: 'blueprint' },
            { id: 'libraries', label: labelOf(t, 'tab.libraries'), icon: 'folder' },
            { id: 'sync', label: labelOf(t, 'tab.sync'), icon: 'sync' },
            { id: 'settings', label: labelOf(t, 'tab.settings'), icon: 'gear' },
            { id: 'trash', label: `${labelOf(t, 'trash.tab')} (${trash.length})`, icon: 'trash' },
          ]

          return h('div', { className: 'mcb-shell', 'data-mc-studio': true },
            h('header', { className: 'mcb-header' },
              h('div', { className: 'mcb-brand' },
                h('span', { className: 'mcb-brandMark' }, icon('blueprint', 22)),
                h('div', { className: 'mcb-brandText' },
                  h('h2', { className: 'mcb-title' }, labelOf(t, 'app.title')),
                  h('p', { className: 'mcb-subtitle' }, labelOf(t, 'app.subtitle')),
                ),
              ),
              h('div', { className: 'mcb-headerActions' },
                h('span', { className: 'mcb-chip' },
                  labelOf(t, 'brief.selected'), ' ',
                  h('strong', null, selectedKeys.size),
                ),
                h('button', {
                  type: 'button',
                  className: 'mcb-btn',
                  'data-active': showBrief || undefined,
                  onClick: () => setShowBrief(v => !v),
                }, icon('copy', 14), labelOf(t, 'brief.toggle')),
                h('button', {
                  type: 'button', className: 'mcb-btn mcb-iconBtn', title: labelOf(t, 'common.refresh'),
                  'aria-label': labelOf(t, 'common.refresh'), disabled: !!busy, onClick: () => { void refresh() },
                }, icon('refresh', 15)),
                h('button', {
                  type: 'button', className: 'mcb-btn mcb-iconBtn', title: labelOf(t, 'common.close'),
                  'aria-label': labelOf(t, 'common.close'), onClick: closeWorkshop,
                }, icon('close', 15)),
              ),
            ),
            h('nav', { className: 'mcb-tabs', role: 'tablist' },
              ...tabs.map(entry => h('button', {
                key: entry.id, type: 'button', role: 'tab',
                'aria-selected': tab === entry.id,
                'data-active': tab === entry.id || undefined,
                className: 'mcb-tab',
                onClick: () => setTab(entry.id),
              }, icon(entry.icon, 14), entry.label)),
            ),
            toast && h('div', { className: 'mcb-toast', 'data-tone': toast.tone, role: 'status' },
              icon(toast.tone === 'error' ? 'close' : 'check', 14), toast.text,
            ),
            data?.warnings?.length > 0 && h('div', { className: 'mcb-toast', 'data-tone': 'error', role: 'alert' }, data.warnings[0]),
            showBrief && h('div', { className: 'mcb-brief' },
              h('label', { className: 'mcb-label', htmlFor: 'mcb-brief-text' }, labelOf(t, 'brief.label')),
              h('textarea', {
                id: 'mcb-brief-text', className: 'mcb-textarea', value: brief,
                placeholder: labelOf(t, 'brief.placeholder'),
                onChange: e => setBrief(e.target.value),
              }),
              h('div', { className: 'mcb-row', style: { marginTop: 8 } },
                h('button', { type: 'button', className: 'mcb-btn', 'data-variant': 'primary', onClick: doCopyBrief },
                  icon('copy', 14), labelOf(t, 'brief.copy')),
                h('span', { className: 'mcb-hint', style: { margin: 0 } },
                  `${labelOf(t, 'brief.selected')}: ${Array.from(selectedKeys).sort().join(', ') || labelOf(t, 'brief.none')}`,
                ),
              ),
            ),
            h('div', { className: 'mcb-body' },
              tab === 'library' && h('div', { className: 'mcb-libraryView' },
                h('aside', { className: 'mcb-filterRail' },
                  h('div', null,
                    h('h3', { className: 'mcb-sectionTitle' }, labelOf(t, 'lib.active')),
                    h('select', {
                      className: 'mcb-select', 'aria-label': labelOf(t, 'lib.filter'),
                      value: filters.library, onChange: e => updateFilter('library', e.target.value),
                    },
                      h('option', { value: '' }, labelOf(t, 'lib.all')),
                      ...libraries.map(lib => h('option', { key: lib.id, value: lib.id },
                        `${lib.name || lib.id}${lib.writable ? ` · ${labelOf(t, 'common.writable')}` : ''}`,
                      )),
                    ),
                  ),
                  h('div', null,
                    h('h3', { className: 'mcb-sectionTitle' }, labelOf(t, 'tab.library')),
                    h('div', { className: 'mcb-catList' },
                      h('button', {
                        type: 'button', className: 'mcb-catBtn',
                        'data-active': !filters.category || undefined,
                        onClick: () => updateFilter('category', ''),
                      }, labelOf(t, 'common.all'),
                        h('span', null, counts.all || items.length)),
                      ...categories.map(cat => h('button', {
                        key: cat, type: 'button', className: 'mcb-catBtn',
                        'data-active': filters.category === cat || undefined,
                        onClick: () => updateFilter('category', cat),
                      }, labelOf(t, `cat.${cat}`) === `cat.${cat}` ? cat : labelOf(t, `cat.${cat}`))),
                    ),
                  ),
                  h('div', null,
                    h('h3', { className: 'mcb-sectionTitle' }, labelOf(t, 'detail.status')),
                    h('div', { className: 'mcb-catList' },
                      h('button', { type: 'button', className: 'mcb-catBtn',
                        'aria-pressed': !!filters.favorite, 'data-active': filters.favorite || undefined,
                        onClick: () => updateFilter('favorite', !filters.favorite),
                      }, icon('star', 14), labelOf(t, 'item.favorited')),
                      ...['', ...STATUS_KEYS].map(status => h('button', {
                        key: status || 'all', type: 'button', className: 'mcb-catBtn',
                        'data-active': filters.status === status || undefined,
                        onClick: () => updateFilter('status', status),
                      }, status ? labelOf(t, `status.${status}`) : labelOf(t, 'common.all'),
                        status ? counts[status] : counts.all)),
                    ),
                  ),
                ),
                h('div', { className: 'mcb-mainCol' },
                  h('div', { className: 'mcb-toolbar' },
                    h('div', { className: 'mcb-search' },
                      h('input', {
                        type: 'search', className: 'mcb-input', value: filters.query,
                        placeholder: labelOf(t, 'common.search'),
                        'aria-label': labelOf(t, 'common.search'),
                        onChange: e => updateFilter('query', e.target.value),
                      }),
                    ),
                    h('div', { className: 'mcb-selectWrap' },
                      h('label', { className: 'mcb-label' }, labelOf(t, 'lib.target')),
                      h('select', {
                        className: 'mcb-select', value: targetLibrary,
                        'aria-label': labelOf(t, 'lib.target'),
                        onChange: e => setTargetLibrary(e.target.value),
                      },
                        h('option', { value: '' }, labelOf(t, 'common.none')),
                        ...promoteTargets.map(lib => h('option', { key: lib.id, value: lib.id },
                          `${lib.name || lib.id} (${lib.id})`,
                        )),
                      ),
                    ),
                    h('div', { className: 'mcb-counts' },
                      h('span', { className: 'mcb-chip' }, formatVars(labelOf(t, 'common.count'), { count: total })),
                    ),
                  ),
                  loading && !data
                    ? h('div', { className: 'mcb-empty' }, icon('refresh', 20), labelOf(t, 'common.loading'))
                    : loadError
                      ? h('div', { className: 'mcb-empty', role: 'alert' },
                        icon('close', 20), formatVars(labelOf(t, 'toast.error'), { message: loadError }),
                        h('button', { type: 'button', className: 'mcb-btn', onClick: () => { void refresh() } },
                          labelOf(t, 'common.refresh')),
                      )
                      : visible.length === 0
                        ? h('div', { className: 'mcb-empty' }, icon('blueprint', 22), labelOf(t, 'common.empty'))
                        : h('div', { key: requestKey, className: 'mcb-grid', tabIndex: 0, role: 'region', 'aria-label': labelOf(t, 'tab.library') },
                          ...visible.map(item => {
                            const key = `${item.library}:${item.id}`
                            const used = selectedKeys.has(key)
                            const isPreview = typeof item.preview === 'string' && item.preview.startsWith('data:image/png;base64,')
                            const statusLabel = labelOf(t, `status.${item.status}`)
                            const catLabel = labelOf(t, `cat.${item.category}`)
                            return h('article', {
                              key, className: 'mcb-card', 'data-selected': used || undefined,
                            },
                              h('div', { className: 'mcb-thumb' },
                                h('span', { className: 'mcb-thumbGrid', 'aria-hidden': true }),
                                isPreview
                                  ? h('img', { src: item.preview, alt: item.name || item.id, loading: 'lazy' })
                                  : h('div', { className: 'mcb-thumbPlaceholder' },
                                    icon('blueprint', 26),
                                    h('strong', null, catLabel === `cat.${item.category}` ? item.category : catLabel),
                                    h('span', null, labelOf(t, 'item.noPreview')),
                                  ),
                                h('div', { className: 'mcb-thumbBadges' },
                                  item.status && h('span', {
                                    className: 'mcb-badge', 'data-status': item.status,
                                  }, statusLabel === `status.${item.status}` ? item.status : statusLabel),
                                  used && h('span', { className: 'mcb-badge' }, icon('check', 10), labelOf(t, 'item.used')),
                                  item.favorite && h('span', { className: 'mcb-badge' }, icon('star', 10)),
                                ),
                              ),
                              h('div', { className: 'mcb-cardBody' },
                                h('h4', { className: 'mcb-cardTitle', title: item.name || item.id }, item.name || item.id),
                                h('div', { className: 'mcb-cardMeta' },
                                  h('span', null, item.library),
                                  h('span', null, '·'),
                                  h('span', null, catLabel === `cat.${item.category}` ? item.category : catLabel),
                                  item.version && h('span', null, `v${item.version}`),
                                ),
                                item.description && h('p', { className: 'mcb-cardDesc', title: item.description }, item.description),
                                item.minDataVersion !== undefined && item.maxDataVersion !== undefined
                                  && h('div', { className: 'mcb-cardMeta' },
                                    formatVars(labelOf(t, 'item.dataVersion'), {
                                      min: item.minDataVersion, max: item.maxDataVersion,
                                    }),
                                  ),
                                Array.isArray(item.tags) && item.tags.length > 0
                                  && h('div', { className: 'mcb-tags' },
                                    ...item.tags.slice(0, 4).map(tag => h('span', { key: tag, className: 'mcb-tag' }, tag)),
                                  ),
                              ),
                              h('div', { className: 'mcb-cardActions' },
                                h('button', {
                                  type: 'button', className: 'mcb-btn mcb-sm', 'data-variant': used ? 'primary' : undefined,
                                  disabled: !!busy || !['verified','featured'].includes(item.status), onClick: () => doUse(item),
                                }, icon(used ? 'check' : 'plus', 12), labelOf(t, used ? 'item.used' : 'item.use')),
                                h('button', {
                                  type: 'button', className: 'mcb-btn mcb-sm', 'data-active': item.favorite || undefined,
                                  title: labelOf(t, item.favorite ? 'item.favorited' : 'item.favorite'),
                                  disabled: !!busy, onClick: () => doFavorite(item),
                                }, icon('star', 12)),
                                h('button', {
                                  type: 'button', className: 'mcb-btn mcb-sm',
                                  disabled: !!busy, onClick: () => openDetail(item),
                                }, icon('eye', 12), labelOf(t, 'item.detail')),
                                recycleButton(item, false, true),
                                (item.status === 'featured' || item.status === 'verified')
                                  && targetLibrary && targetLibrary !== 'personal' && targetLibrary !== item.library && h('button', {
                                  type: 'button', className: 'mcb-btn mcb-sm',
                                  title: labelOf(t, 'item.promoteHint'),
                                  disabled: !!busy, onClick: () => doPromote(item),
                                }, icon('arrowUp', 12), labelOf(t, 'item.promote')),
                              ),
                            )
                          }),
                        ),
                  totalPages > 1 && h('div', { className: 'mcb-pagination' },
                    h('button', {
                      type: 'button', className: 'mcb-btn mcb-sm', disabled: safePage <= 0,
                      onClick: () => setPage(p => Math.max(0, p - 1)),
                    }, labelOf(t, 'common.prev')),
                    formatVars(labelOf(t, 'common.page'), { page: safePage + 1, total: totalPages }),
                    h('button', {
                      type: 'button', className: 'mcb-btn mcb-sm', disabled: safePage >= totalPages - 1,
                      onClick: () => setPage(p => Math.min(totalPages - 1, p + 1)),
                    }, labelOf(t, 'common.next')),
                  ),
                ),
              ),
              tab === 'trash' && h('div', { className: 'mcb-scroll' },
                h('h3', { className: 'mcb-sectionTitle' }, labelOf(t, 'trash.tab')),
                h('p', { className: 'mcb-sectionHint' }, labelOf(t, 'trash.hint')),
                loadError ? h('p', { role: 'alert' }, loadError) : !trash.length
                  ? h('div', { className: 'mcb-empty' }, icon('trash', 22), labelOf(t, loading ? 'common.loading' : 'trash.empty'))
                  : h('div', { className: 'mcb-libList' }, ...trash.map(item => h('section', { className: 'mcb-libCard', key: item.token },
                    h('h4', { className: 'mcb-libTitle' }, item.name),
                    h('div', { className: 'mcb-libRoot' }, `${item.library} · ${item.id}`),
                    h('div', { className: 'mcb-row' },
                      item.status && h('span', { className: 'mcb-badge', 'data-status': item.status }, labelOf(t, `status.${item.status}`)),
                      item.category && h('span', null, labelOf(t, `cat.${item.category}`)),
                      item.deleted && h('time', { dateTime: item.deleted }, item.deleted.replace('T', ' ')),
                    ),
                    !item.connected && h('div', { className: 'mcb-libRoot' }, item.root),
                    !item.connected && h('button', { type: 'button', className: 'mcb-btn',
                      onClick: () => { setPath('import', item.root); setTab('libraries') },
                    }, labelOf(t, 'trash.connect')),
                    recycleButton(item, true),
                  ))),
              ),
              tab === 'libraries' && h('div', { className: 'mcb-scroll' },
                h('div', { className: 'mcb-formGrid' },
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, icon('plus', 14), ' ', labelOf(t, 'lib.create')),
                    help('lib.createHint'),
                    h('div', { className: 'mcb-inlineForm' },
                      h('div', null, h('input', { className: 'mcb-input', maxLength: 40, value: newName,
                        placeholder: labelOf(t,'lib.newName'), 'aria-label': labelOf(t,'lib.newName'),
                        onChange: e => setNewName(e.target.value), disabled: !!busy })),
                      h('button', { type:'button', className:'mcb-btn', 'data-variant':'primary',
                        disabled: !!busy || !newName.trim(), onClick: createLibrary }, labelOf(t,'lib.create')),
                    ),
                    help('lib.next', true),
                  ),
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, icon('folder', 14), ' ', labelOf(t, 'lib.add')),
                    help('lib.importHint'),
                    h('div', { className: 'mcb-inlineForm' },
                      h('div', null, h('input', { className:'mcb-input', value:paths.import,
                        'aria-label':labelOf(t,'sync.importPath'), placeholder:labelOf(t,'common.pathHint'),
                        onChange:e => setPath('import',e.target.value) })),
                      h('button', { type:'button', className:'mcb-btn', disabled:!!busy || !paths.import.trim(),
                        onClick:() => void execute(labelOf(t,'sync.import'), () => call('import',{path:paths.import.trim()}),
                          {after:() => setPath('import','')}) }, labelOf(t,'sync.import')),
                    ),
                    help('lib.importExample'),
                  ),
                ),
                h('h3', { className: 'mcb-sectionTitle' }, labelOf(t, 'tab.libraries')),
                libraries.length === 0
                  ? h('div', { className: 'mcb-empty' }, icon('folder', 22), labelOf(t, 'lib.empty'))
                  : h('div', { className: 'mcb-libList' },
                    ...libraries.map(lib => h('section', { key: lib.id, className: 'mcb-libCard' },
                      h('div', { className: 'mcb-libHead' },
                        h('span', { className: 'mcb-brandMark', style: { width: 32, height: 32 } }, icon('folder', 16)),
                        h('div', { style: { minWidth: 0 } },
                          h('h4', { className: 'mcb-libTitle' }, lib.name || lib.id),
                          h('div', { className: 'mcb-cardMeta' },
                            lib.id === 'personal'
                              ? h('span', { className: 'mcb-badge' }, labelOf(t, 'lib.personal'))
                              : h('span', { className: 'mcb-badge', 'data-status': lib.writable ? 'verified' : undefined },
                                labelOf(t, lib.writable ? 'common.writable' : 'common.readonly')),
                            h('span', null, formatVars(labelOf(t, 'lib.count'), { count: lib.count || 0 })),
                            h('span', null, labelOf(t, lib.synced ? 'lib.linked' : 'lib.local')),
                            lib.version && h('span', null, formatVars(labelOf(t, 'lib.version'), { version: lib.version })),
                          ),
                        ),
                      ),
                      h('div', { className: 'mcb-libRoot' }, lib.root || ''),
                      h('div', { className: 'mcb-row' },
                        lib.writable && lib.id !== 'personal' && h('button', {
                          type:'button', className:'mcb-btn mcb-sm', 'data-variant':'primary', onClick:() => fillLibrary(lib.id),
                        }, icon('plus',12),labelOf(t,'lib.fill')),
                        h('button', { type:'button', className:'mcb-btn mcb-sm', onClick:() => browse(lib.id) }, labelOf(t,'lib.browse')),
                        h('button', {
                          type: 'button', className: 'mcb-btn mcb-sm',
                          onClick: () => { setTab('sync'); setSyncLibrary(lib.id); setHistory(null) },
                        }, icon('sync', 12), labelOf(t, 'tab.sync')),
                        h('button', {
                          type: 'button', className: 'mcb-btn mcb-sm',
                          disabled: !!busy || !lib.synced, onClick: () => { void doHistory(lib.id) },
                        }, icon('clock', 12), labelOf(t, 'sync.history')),
                        lib.id !== 'personal' && h('button', {
                          type: 'button', className: 'mcb-btn mcb-sm', 'data-variant': 'danger',
                          disabled: !!busy,
                          onClick: () => confirmAction({
                            title: labelOf(t, 'remove.title'),
                            message: formatVars(labelOf(t, 'remove.message'), { library: lib.id }),
                            danger: true,
                            run: () => execute(labelOf(t, 'tab.libraries'), () => call('remove', { library: lib.id })),
                          }),
                        }, icon('trash', 12), labelOf(t, 'lib.unmount')),
                      ),
                    )),
                  ),
              ),
              tab === 'sync' && h('div', { className: 'mcb-scroll' },
                h('div', { className: 'mcb-row', style:{marginTop:16} },
                  h('h3', { className: 'mcb-sectionTitle', style:{margin:0} }, labelOf(t, 'tab.sync')),
                  h('button',{type:'button',className:'mcb-btn mcb-sm',onClick:()=>setTab('libraries')},icon('folder',12),labelOf(t,'tab.libraries')),
                ),
                help('sync.guide'),
                h('div', { className: 'mcb-formGrid' },
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, icon('folder', 14), ' ', labelOf(t, 'sync.backup')),
                    h('label',{className:'mcb-label',htmlFor:'mcb-backup-source'},labelOf(t,'sync.library')),
                    h('select', {
                      id:'mcb-backup-source',
                      className: 'mcb-select', value: syncLibrary, disabled: !!busy,
                      'aria-label': labelOf(t, 'sync.library'),
                      onChange: e => { setSyncLibrary(e.target.value); setHistory(null) },
                    },
                      h('option', { value: '' }, labelOf(t, 'common.none')),
                      ...libraries.map(lib => h('option', { key: lib.id, value: lib.id },
                        `${lib.name || lib.id} (${lib.id})`,
                      )),
                    ),
                    syncTarget ? h('p',{className:'mcb-note'},formatVars(labelOf(t,'sync.ready'),{count:syncTarget.count,ready:syncTarget.exportable})) : help('sync.choose',true),
                    help('sync.backupHint'),
                    h('label', { className: 'mcb-label',htmlFor:'mcb-backup-path' }, labelOf(t, 'sync.exportPath')),
                    h('div', { className: 'mcb-inlineForm' },
                      h('div', null,
                        h('input', {
                          id:'mcb-backup-path',className: 'mcb-input', value: paths.export,
                          placeholder: 'D:\\Minecraft\\backup.zip',
                          onChange: e => setPath('export', e.target.value),
                        }),
                      ),
                      h('button', {
                        type: 'button', className: 'mcb-btn', disabled: !!busy || !syncTarget?.exportable || !paths.export.trim(),
                        onClick: () => void execute(labelOf(t, 'sync.export'), () => call('export', {
                          library: syncLibrary, path: paths.export.trim(),
                        })),
                      }, icon('download', 14), labelOf(t, 'sync.export')),
                    ),
                  ),
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, icon('plus', 14), ' ', labelOf(t, 'sync.newParts')),
                    help('sync.collectHint'),
                    help('sync.collectExample',true),
                    h('label', { className: 'mcb-label',htmlFor:'mcb-candidates' }, labelOf(t, 'sync.collectPath')),
                    h('div', { className: 'mcb-inlineForm' },
                      h('div', null,
                        h('input', {
                          id:'mcb-candidates',className: 'mcb-input', value: paths.collect,
                          placeholder: labelOf(t, 'common.pathHint'),
                          onChange: e => setPath('collect', e.target.value),
                        }),
                      ),
                      h('button', {
                        type: 'button', className: 'mcb-btn', disabled: !!busy || !paths.collect.trim(),
                        onClick: () => void execute(labelOf(t, 'sync.collect'), () => call('collect', { path: paths.collect.trim() }),{after:result=>{
                          setPath('collect','')
                          if (result.count) browse('personal','candidate')
                        }}),
                      }, labelOf(t, 'sync.collect')),
                    ),
                    help('sync.reviewHint',true),
                    h('button',{type:'button',className:'mcb-btn',onClick:()=>browse('personal','candidate')},labelOf(t,'sync.review')),
                  ),
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, icon('sync', 14), ' ', labelOf(t, 'sync.download')),
                    h('label', { className: 'mcb-label',htmlFor:'mcb-sync-url' }, labelOf(t, 'sync.repo')),
                    h('input', {
                      id:'mcb-sync-url',className: 'mcb-input', value: paths.repoUrl ?? savedRepo,
                      placeholder: labelOf(t, 'common.urlHint'),
                      onChange: e => setPath('repoUrl', e.target.value),
                    }),
                    h('p', { className: 'mcb-hint' }, labelOf(t, 'sync.hosted')),
                    h('button', {
                      type: 'button', className: 'mcb-btn', disabled: !!busy || !validUrl(repoUrl),
                      onClick: () => void execute(labelOf(t, 'sync.clone'), () => call('clone', { url: repoUrl })),
                    }, icon('download', 14), labelOf(t, 'sync.clone')),
                    !!repoUrl && !validUrl(repoUrl) && help('sync.invalidUrl'),
                    !canSync ? help(syncTarget ? 'sync.linkHelp' : 'sync.choose',true) : !remoteUrl
                      ? h('p',{className:'mcb-note'},remote?.error || labelOf(t,'common.loading')) : h(React.Fragment,null,
                    h('h3',null,labelOf(t,'tab.sync'),' · ',syncTarget.name),
                    h('div',{className:'mcb-note'},labelOf(t,'sync.linkedUrl'),h('div',{className:'mcb-libRoot'},remoteUrl)),
                    help('sync.updateHint'),
                    h('div', { className: 'mcb-row' },
                      h('button', {
                        type: 'button', className: 'mcb-btn',
                        disabled: !!busy || !validUrl(remoteUrl),
                        onClick: () => void execute(labelOf(t, 'sync.check'), () => call('check', {
                          library: syncLibrary, url: remoteUrl,
                        }), {success:r=>formatVars(labelOf(t,r.local_only_changes?'sync.localEdits':r.up_to_date?'sync.current':'sync.changed'),{count:r.items})}),
                      }, icon('eye', 14), labelOf(t, 'sync.check')),
                      h('button', {
                        type: 'button', className: 'mcb-btn',
                        disabled: !!busy || !syncTarget.writable || !validUrl(remoteUrl),
                        onClick: () => void execute(labelOf(t, 'sync.pull'), () => call('pull', {
                          library: syncLibrary, url: remoteUrl,
                        }),{success:r=>labelOf(t,r.pushed===false?'sync.same':'sync.saved')}),
                      }, icon('download', 14), labelOf(t, 'sync.pull')),
                      h('button', {type:'button',className:'mcb-btn',disabled:!!busy,onClick:()=>void doHistory(syncLibrary)},icon('clock',14),labelOf(t,'sync.history')),
                    ),
                    help('sync.uploadHint',true),
                    h('div', { className: 'mcb-row' },
                      h('button', {
                        type: 'button', className: 'mcb-btn', 'data-variant': 'danger',
                        disabled: !!busy || !syncTarget.writable || !validUrl(remoteUrl),
                        onClick: () => confirmAction({
                          title: labelOf(t, 'publish.title'),
                          message: formatVars(labelOf(t, 'publish.message'), {
                            library: syncTarget.name, url: remoteUrl,
                          }),
                          danger: true,
                          run: () => execute(labelOf(t, 'sync.publish'), () => call('publish', {
                            library: syncLibrary, url: remoteUrl,
                          }),{success:r=>labelOf(t,r.pushed?'sync.sent':'sync.same')}),
                        }),
                      }, icon('upload', 14), labelOf(t, 'sync.publish')),
                    ),
                    ),
                  ),
                ),
                history && history.library === syncLibrary && h('section', { className: 'mcb-formCard', style: { marginTop: 12 } },
                  h('h3', null, icon('clock', 14), ' ', labelOf(t, 'sync.revisions'), ' · ', history.library),
                  history.revisions.length === 0
                    ? h('p', { className: 'mcb-hint' }, labelOf(t, 'sync.noRevisions'))
                    : h('div', { className: 'mcb-revList' },
                      ...history.revisions.map(rev => h('div', { key: rev.id, className: 'mcb-revRow' },
                        h('div', { style: { minWidth: 0 } },
                          h('div', { className: 'mcb-revId' }, rev.id),
                          h('div', { className: 'mcb-revTitle', title: rev.title || '' }, rev.title || ''),
                        ),
                        h('button', {
                          type: 'button', className: 'mcb-btn mcb-sm', disabled: !!busy,
                          onClick: () => confirmAction({
                            title: labelOf(t, 'restore.title'),
                            message: formatVars(labelOf(t, 'restore.message'), {
                              library: history.library, revision: rev.id,
                            }),
                            danger: true,
                            run: () => execute(labelOf(t, 'sync.restore'), () => call('restore', {
                              library: history.library, revision: rev.id,
                            }),{success:()=>labelOf(t,'sync.reverted')}),
                          }),
                        }, labelOf(t, 'sync.restore')),
                      )),
                    ),
                ),
              ),
              tab === 'settings' && h('div', { className: 'mcb-settingsGrid' },
                h('div',{className:'mcb-stack'},
                h('section', { className: 'mcb-formCard' },
                  h('h3', null, labelOf(t, 'settings.modeTitle')),
                  h('p', { className: 'mcb-hint', style: { marginTop: 0 } }, labelOf(t, 'settings.modeHint')),
                  h('div', { className: 'mcb-choiceGrid' },
                    ...MODE_KEYS.map(mode => h('button', {
                      key: mode, type: 'button', className: 'mcb-choice',
                      'data-active': settings.mode === mode || undefined,
                      'aria-pressed': settings.mode === mode,
                      onClick: () => patchSettings({ mode, ...(teamError && mode!=='custom' ? {customTeam:data?.settings?.customTeam || {}} : {}) }),
                    }, labelOf(t, `mode.${mode}`))),
                  ),
                  help(`help.${settings.mode}`,true),
                  custom && h('div',null,
                    h('div',{className:'mcb-row',style:{justifyContent:'space-between'}},
                      h('h3',null,labelOf(t,'team.title')),
                      h('button',{type:'button',className:'mcb-btn mcb-sm',disabled:automatic,
                        onClick:()=>patchSettings({customTeam:{}})},labelOf(t,'team.reset'))),
                    assigned && h(React.Fragment,null,
                      h('div',{className:'mcb-budget','aria-hidden':true},
                        ...Array.from({length:settings.maxAgents},(_,index)=>h('i',{key:index,'data-used':index<used||undefined}))),
                      h('strong',{style:{fontSize:13},'aria-live':'polite'},formatVars(labelOf(t,'team.count'),{used,limit:settings.maxAgents})),
                      teamError && h('p',{role:'alert',className:'mcb-assignmentError'},teamError),
                      ...Object.entries(TEAM_LIMITS).map(([key,limit])=>h('div',{className:'mcb-assignment',key},
                        h('div',null,h('label',{htmlFor:`mcb-role-${key}`},labelOf(t,`team.${key}`)),
                          h('p',{className:'mcb-hint',id:`mcb-job-${key}`},labelOf(t,`job.${key}`))),
                        h('select',{className:'mcb-select',id:`mcb-role-${key}`,value:assigned[key],
                          'aria-describedby':`mcb-job-${key}`,onChange:e=>patchSettings({customTeam:{...assigned,[key]:Number(e.target.value)}})},
                          ...Array.from({length:limit+1},(_,n)=>h('option',{key:n,value:n},n))),
                      )),
                    ),
                  ),
                  h('h3',null,labelOf(t,'help.preview')),
                  h('div',{'aria-live':'polite'},teamError ? labelOf(t,'team.adjust') : estimateError || (estimate ? estimate.map(row =>
                    h('div',{key:row.mode,className:'mcb-estimate'},
                      h('strong',null,labelOf(t,`mode.${row.mode}`)),
                      h('span',null,row.overBudget ? labelOf(t,'team.adjust') : [formatVars(labelOf(t,'help.team'),{people:row.headcount,drafts:row.variants}),
                        row.mode==='custom' ? teamText(row.team) : [row.fuse_role && labelOf(t,'help.fusion'),labelOf(t,row.independent_review?'help.reviewOn':'help.reviewOff')].filter(Boolean).join(' · ')].join(' · ')),
                    )) : labelOf(t,'common.loading'))),
                ),
                h('section',{className:'mcb-formCard'},
                  h('h3',null,labelOf(t,'settings.github')),
                  h('input',{className:'mcb-input',value:settings.github || '', 'aria-label':labelOf(t,'settings.github'),
                    placeholder:labelOf(t,'common.urlHint'),onChange:e=>patchSettings({github:e.target.value})}),
                  settings.github && !validUrl(settings.github) ? help('sync.invalidUrl',true) : help('help.github'),
                ),
                ),
                h('div',{className:'mcb-stack'},
                h('section', { className: 'mcb-formCard' },
                  h('h3', null, labelOf(t, 'settings.reuseTitle')),
                  h('p', { className: 'mcb-hint', style: { marginTop: 0 } }, labelOf(t, 'settings.reuseHint')),
                  h('div', { className: 'mcb-choiceGrid' },
                    ...REUSE_KEYS.map(reuse => h('button', {
                      key: reuse, type: 'button', className: 'mcb-choice',
                      'data-active': settings.reuse === reuse || undefined,
                      'aria-pressed': settings.reuse === reuse,
                      onClick: () => patchSettings({ reuse }),
                    }, labelOf(t, `reuse.${reuse}`))),
                  ),
                  help(`help.${settings.reuse}`,true),
                  settings.reuse === 'specified' && !settings.selected.length && help('help.noneSelected'),
                  h('label', { className: 'mcb-label', style: { marginTop: 6 } }, labelOf(t, 'settings.selectionTitle')),
                  h('div', { className: 'mcb-row' },
                    ...SELECTION_KEYS.map(sel => h('button', {
                      key: sel, type: 'button', className: 'mcb-btn mcb-sm',
                      'data-active': settings.selection === sel || undefined,
                      'aria-pressed': settings.selection === sel,
                      onClick: () => patchSettings({ selection: sel }),
                    }, labelOf(t, `selection.${sel}`))),
                  ),
                  help(`help.${settings.selection}`),
                ),
                h('section',{className:'mcb-formCard'},
                  h('h3', null, labelOf(t, 'settings.selected'), ' (', settings.selected.length, ')'),
                  !settings.selected.length ? help('settings.selectedEmpty') : h('div', {className:'mcb-selectedList'},
                    ...settings.selected.map(key=>h('div',{key,className:'mcb-selectedRow'},
                      h('span',{style:{overflowWrap:'anywhere'}},key),
                      h('button',{type:'button',className:'mcb-btn mcb-sm',disabled:!!busy,onClick:()=>{
                        const [library,id]=key.split(':'); doUse({library,id})
                      }},labelOf(t,'settings.removeSelected')),
                    ))),
                  h('button',{type:'button',className:'mcb-btn',onClick:()=>browse()},labelOf(t,'lib.browse')),
                ),
                ),
                h('section', { className: 'mcb-formCard' },
                  h('h3', null, labelOf(t, 'settings.switches')),
                  h('div', { className: 'mcb-numRow', style:custom ? {gridTemplateColumns:'repeat(2,1fr)'} : undefined },
                    ...[
                      ['maxAgents', labelOf(t, 'settings.maxAgents'), 1, 8],
                      ['variants', labelOf(t, 'settings.variants'), 1, 4],
                      ['retries', labelOf(t, 'settings.retries'), 0, 3],
                    ].filter(([key])=>!custom || key!=='variants').map(([key, title, min, max]) => h('div', { key },
                      h('label', { className: 'mcb-label', htmlFor: `mcb-num-${key}` }, title),
                      h('input', {
                        id: `mcb-num-${key}`, type: 'number', className: 'mcb-input',
                        min, max, value: settings[key],
                        onChange: e => {
                          const n = Number(e.target.value)
                          if (Number.isFinite(n)) patchSettings({ [key]: Math.min(max, Math.max(min, Math.round(n))) })
                        },
                      }),
                    )),
                  ),
                  help(custom?'team.budgetHint':'help.numbers',true),
                  custom && assigned && h('strong',{style:{fontSize:12}},teamText(assigned)),
                  ...[
                    ['research', 'settings.research'],
                    ['extract', 'settings.extract'],
                    ['independentReview', 'settings.independentReview'],
                    ['split', 'settings.split'],
                    ['memory', 'settings.memory'],
                  ].filter(([key])=>!custom || key!=='independentReview').map(([key, labelKey]) => h('div', { key, className: 'mcb-switchRow' },
                    h('div', null, h('strong',null,labelOf(t,labelKey)),help(`help.${key}`)),
                    h('button', {
                      type: 'button', role: 'switch', className: 'mcb-switch',
                      'aria-checked': !!settings[key], 'aria-label': labelOf(t, labelKey),
                      onClick: () => patchSettings({ [key]: !settings[key] }),
                    }),
                  )),
                ),
              ),
              tab === 'settings' && h('div',{className:'mcb-saveBar'},
                help('help.save'),
                h('div',{className:'mcb-row'},settingsDirty && help('settings.unsaved'),
                  h('button',{type:'button',className:'mcb-btn','data-variant':'primary',
                    disabled:!!busy || !settingsDirty || !!teamError || !!(settings.github && !validUrl(settings.github)),onClick:doSaveSettings},
                    icon('check',14),labelOf(t,'settings.save'))),
              ),
            ),
            detail && h('div', {
              className: 'mcb-detailBackdrop',
              onClick: e => { if (e.target === e.currentTarget) setDetail(null) },
            },
              h('section', { className: 'mcb-detail', role: 'dialog', 'aria-label': labelOf(t, 'detail.title') },
                h('div', { className: 'mcb-detailHead' },
                  h('h3', { style: { margin: 0, fontSize: 14 } }, labelOf(t, 'detail.title')),
                  h('button', {
                    type: 'button', className: 'mcb-btn mcb-iconBtn', style: { marginLeft: 'auto' },
                    'aria-label': labelOf(t, 'common.close'), onClick: () => setDetail(null),
                  }, icon('close', 14)),
                ),
                h('div', { className: 'mcb-detailBody' },
                  detail.error && h('div', { className: 'mcb-toast', 'data-tone': 'error', role: 'alert' }, detail.error),
                  h('div', { className: 'mcb-detailTop' },
                    h('div', { className: 'mcb-detailThumb' },
                      typeof detail.item.preview === 'string' && detail.item.preview.startsWith('data:image/png;base64,')
                        ? h('img', { src: detail.item.preview, alt: detail.item.name || detail.item.id })
                        : icon('blueprint', 36),
                    ),
                    h('div', { className: 'mcb-detailMeta' },
                      h('h4', { style: { margin: '0 0 4px', fontSize: 15 } }, detail.item.name || detail.item.id),
                      ...[
                        ['detail.id', detail.item.id],
                        ['detail.library', detail.item.library],
                        ['detail.category', detail.item.category],
                        ['detail.status', detail.item.status ? labelOf(t, `status.${detail.item.status}`) : ''],
                        ['detail.version', detail.item.version],
                        ['item.dataVersion', detail.item.minDataVersion !== undefined
                          ? formatVars(labelOf(t, 'item.dataVersion'), {
                            min: detail.item.minDataVersion, max: detail.item.maxDataVersion,
                          }) : ''],
                      ].filter(pair => pair[1] !== undefined && pair[1] !== null && pair[1] !== '')
                        .map(([key, value]) => h('div', { key, className: 'mcb-kv' },
                          h('span', null, labelOf(t, key)), h('span', null, String(value)),
                        )),
                    ),
                  ),
                  detail.item.description && h('p', { style: { margin: 0, fontSize: 12.5, lineHeight: 1.6 } }, detail.item.description),
                  Array.isArray(detail.item.tags) && detail.item.tags.length > 0
                    && h('div', null,
                      h('div', { className: 'mcb-label' }, labelOf(t, 'detail.tags')),
                      h('div', { className: 'mcb-tags' },
                        ...detail.item.tags.map(tag => h('span', { key: tag, className: 'mcb-tag' }, tag)),
                      ),
                    ),
                  h('div', null,
                    h('div', { className: 'mcb-label' }, labelOf(t, 'detail.recipe')),
                    detail.item.recipe
                      ? h('pre', { className: 'mcb-code' }, JSON.stringify(detail.item.recipe, null, 2))
                      : h('p', { className: 'mcb-hint' }, detail.loading ? labelOf(t, 'detail.loading') : labelOf(t, 'detail.noRecipe')),
                  ),
                  h('div', { className: 'mcb-row' },
                    h('button', {
                      type: 'button', className: 'mcb-btn', 'data-variant': 'primary', disabled: !!busy || !['verified','featured'].includes(detail.item.status),
                      onClick: () => doUse(detail.item),
                    }, icon('check', 14), labelOf(t, selectedKeys.has(`${detail.item.library}:${detail.item.id}`) ? 'item.used' : 'item.use')),
                    h('button', {
                      type: 'button', className: 'mcb-btn', disabled: !!busy,
                      onClick: () => doFavorite(detail.item),
                    }, icon('star', 14), labelOf(t, detail.item.favorite ? 'item.favorited' : 'item.favorite')),
                    recycleButton(detail.item),
                    libraries.find(lib => lib.id === detail.item.library && lib.writable)
                      && h('select', {
                        className: 'mcb-select', style: { width: 'auto' },
                        'aria-label': labelOf(t, 'detail.status'),
                        value: detail.item.status || '',
                        onChange: e => { if (e.target.value) doReview(detail.item, e.target.value) },
                      },
                        h('option', { value: detail.item.status || '' },
                          labelOf(t, `status.${detail.item.status}`) === `status.${detail.item.status}`
                            ? (detail.item.status || labelOf(t, 'detail.status'))
                            : labelOf(t, `status.${detail.item.status}`),
                        ),
                        ...STATUS_KEYS.filter(status => status !== detail.item.status)
                          .map(status => h('option', { key: status, value: status }, labelOf(t, `status.${status}`))),
                      ),
                    (detail.item.status === 'featured' || detail.item.status === 'verified')
                      && targetLibrary && targetLibrary !== 'personal' && targetLibrary !== detail.item.library && h('button', {
                      type: 'button', className: 'mcb-btn', disabled: !!busy,
                      title: labelOf(t, 'item.promoteHint'), onClick: () => doPromote(detail.item),
                    }, icon('arrowUp', 14), labelOf(t, 'item.promote')),
                  ),
                ),
              ),
            ),
            confirm && h('dialog', { className: 'mcb-confirm', ref: confirmRef, role: 'alertdialog',
              'aria-label': confirm.title, 'aria-describedby': 'mcb-confirm-message',
              onCancel: event => { event.preventDefault(); event.stopPropagation(); setConfirm(null) } },
                h('h3', null, confirm.title),
                h('p', { id: 'mcb-confirm-message' }, confirm.message),
                confirm.danger && h('p', { className: 'mcb-hint', style: { marginTop: -6 } }, labelOf(t, 'confirm.danger')),
                h('div', { className: 'mcb-row', style: { justifyContent: 'flex-end' } },
                  h('button', {
                    type: 'button', className: 'mcb-btn', onClick: () => setConfirm(null),
                  }, labelOf(t, 'common.cancel')),
                  h('button', {
                    type: 'button', className: 'mcb-btn',
                    'data-variant': confirm.danger ? 'danger' : 'primary',
                    onClick: runConfirm,
                  }, confirm.button || labelOf(t, 'common.confirm')),
              ),
            ),
          )
        }

        ctx.slots.inject('sidebar.footer.action', () => ctx.slots.register({
          name: 'sidebar.footer.action',
          id: 'mc-builder-studio',
          order: 20,
          locale: NS,
          label: () => isEnglish() ? 'MC Studio' : '建筑工坊',
        }, FooterAction))

        ctx.slots.inject('shell.overlay', () => ctx.slots.register({
          name: 'shell.overlay',
          id: 'mc-builder-studio-dialog',
          order: 20,
          locale: NS,
        }, StudioDialog))
      },
    }
  },
})
