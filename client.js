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
    const FIXED_TEAMS = ['standard', 'premium', 'master']
    const MODE_KEYS = ['ask', 'energy', ...FIXED_TEAMS, 'smart', 'custom']
    const MODEL_POLICIES = ['default', 'auto', 'quality', 'speed', 'economy', 'manual']
    const PARALLEL_MODES = ['custom', 'save', 'balanced', 'fast', 'host']
    const PARALLEL_SEATS = { save: 4, balanced: 8, fast: 16 }
    const DRAFT_QUALITIES = ['quick', 'standard', 'fine', 'high']
    const SCHEDULES = ['dependencies', 'batch']
    const REUSE_KEYS = ['mixed', 'reuse', 'original', 'specified']
    const SELECTION_KEYS = ['auto', 'manual']
    const ROLE_KEYS = [
      'planners', 'researchers', 'designers', 'integrators',
      'builders', 'roofers', 'interiors', 'landscape', 'decorators',
      'structural', 'artistic', 'access', 'reviewers',
    ]
    const STAGES = [
      { id: 'prepare', roles: ['planners', 'researchers'] },
      { id: 'design', roles: ['designers'] },
      { id: 'integrate', roles: ['integrators'] },
      { id: 'build', roles: ['builders', 'roofers', 'interiors', 'landscape', 'decorators'] },
      { id: 'review', roles: ['structural', 'artistic', 'access', 'reviewers'] },
    ]
    const EXAMPLE_30_TEAM = {
      planners: 2, researchers: 2, designers: 6, integrators: 3,
      builders: 3, roofers: 2, interiors: 2, landscape: 2, decorators: 2,
      structural: 1, artistic: 2, access: 1, reviewers: 1,
    }
    const RECOMMENDED_TEAMS = {
      small: {
        planners: 1, researchers: 0, designers: 2, integrators: 0,
        builders: 1, roofers: 0, interiors: 0, landscape: 0, decorators: 0,
        structural: 1, artistic: 0, access: 0, reviewers: 0,
      },
      normal: {
        planners: 1, researchers: 1, designers: 3, integrators: 1,
        builders: 2, roofers: 1, interiors: 1, landscape: 1, decorators: 1,
        structural: 1, artistic: 1, access: 1, reviewers: 1,
      },
      large: Object.assign({}, EXAMPLE_30_TEAM),
    }
    const MANAGE_MODES = ['auto', 'assisted', 'manual']
    const FUSION_MODES = ['auto', 'always', 'conflicts']
    const FUSION_SCOPES = [
      'planners', 'researchers', 'designers', 'builders', 'roofers',
      'interiors', 'landscape', 'decorators', 'review',
    ]
    const COLLAB_KEYS = FUSION_SCOPES.filter(key => key !== 'review')
    const COLLAB_MODES = ['split', 'compete', 'hybrid']
    const DEFAULT_COLLAB = {
      planners: 'hybrid', researchers: 'split', designers: 'compete',
      builders: 'split', roofers: 'hybrid', interiors: 'hybrid',
      landscape: 'hybrid', decorators: 'split',
    }
    const SCOPE_PHASE = {
      planners: 'prepare', researchers: 'prepare', designers: 'design',
      builders: 'build', roofers: 'build', interiors: 'build',
      landscape: 'build', decorators: 'build', review: 'review',
    }
    const DEFAULT_MANAGEMENT = {
      mode: 'manual',
      countLocks: [],
      modelLocks: [],
      autoModels: true,
      dynamic: false,
      addRoles: false,
      askBudget: true,
      showPlan: true,
      fusionMode: 'auto',
      fusionScopes: ['designers'],
      reusePanel: true,
      keepDecisions: true,
      askConflict: true,
      collaboration: {},
    }
    const PRESET_KEYS = [
      'mode', 'maxAgents', 'projectLimit', 'autoBatch', 'tokenBudget',
      'modelPolicy', 'seatModels', 'parallelMode', 'draftQuality', 'scheduling',
      'roleModels', 'customTeam', 'variants', 'independentReview', 'retries', 'research',
      'management',
    ]
    const COST_KEYS = { low: 'low', medium: 'medium', high: 'high', veryHigh: 'veryHigh' }

    const DEFAULT_SETTINGS = {
      mode: 'ask',
      reuse: 'original',
      selection: 'auto',
      modelPolicy: 'default',
      seatModels: {},
      parallelMode: 'custom',
      draftQuality: 'standard',
      scheduling: 'dependencies',
      maxAgents: 6,
      projectLimit: 30,
      autoBatch: true,
      tokenBudget: 0,
      variants: 3,
      retries: 3,
      research: true,
      extract: false,
      independentReview: true,
      split: true,
      memory: true,
      github: 'https://github.com/WHATAE86/mc-building-library.git',
      selected: [],
      customTeam: {},
      roleModels: {},
      management: Object.assign({}, DEFAULT_MANAGEMENT),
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
        'tab.home': '常用',
        'tab.settings': '进阶',
        'tab.browse': '浏览构件',
        'home.start': '新建会话 → 建筑生成',
        'home.guide': '关闭工坊后，选择这个预设并描述想建的建筑。保存设置不会开工。',
        'home.mode': '建造模式',
        'home.selection': '谁来选稿',
        'home.auto': 'AI 选稿',
        'home.manual': '我来选',
        'home.reuse': '构件使用',
        'home.original': '从头原创',
        'home.more': '分工、模型、预算与方案',
        'home.team': '岗位人数',
        'home.custom': '如需逐岗编辑人数，请选「自定义团队」。',
        'home.modelPolicy': '模型分配',
        'modelPolicy.default': '跟随默认',
        'modelPolicy.auto': 'AI 智能选择',
        'modelPolicy.quality': '质量优先',
        'modelPolicy.speed': '速度优先',
        'modelPolicy.economy': '费用优先',
        'modelPolicy.manual': '手动指定',
        'policyHelp.default': '所有子智能体跟随 DSH 默认模型。已指定的岗位、席位模型和锁会保留，但本次不使用。',
        'policyHelp.auto': '主管按任务从已授权模型中选择，保留指定席位和岗位模型锁。',
        'policyHelp.quality': '优先考虑任务质量，可能增加用时和费用。保留指定席位和岗位模型锁。',
        'policyHelp.speed': '优先考虑响应速度，不保证实际耗时。保留指定席位和岗位模型锁。',
        'policyHelp.economy': '优先考虑降低费用，不保证最低价。保留指定席位和岗位模型锁。',
        'policyHelp.manual': '在进阶页指定岗位或单个席位。先用席位模型，其次是岗位模型，其余跟随 DSH。',
        'models.disabled': '当前不允许主管自动选模。可在进阶的「模型分配」中开启。',
        'models.confirm': '此策略需要允许主管从授权目录中选模。确认同时开启自动选模？原有席位和岗位模型锁不变。',
        'models.role': '岗位',
        'models.all': '全岗统一',
        'models.one': '单个席位',
        'models.number': '席位编号（1–127）',
        'models.inherit': '不指定，按分配策略执行',
        'models.override': '席位设置优先于岗位设置。编号从 1 开始；未启用的席位只保留设置，不增加人数。',
        'models.inspect': '检查已指定项（{count}）',
        'models.check': '检查或修改…',
        'models.invalid': '有 {count} 项不在当前授权目录中，请在「检查已指定项」中查看。',
        'models.mark': '不可用',
        'models.current': '当前计划：该岗位 {count} 席。',
        'models.idle': '第 {seat} 席仅保存偏好，本次不派发。',
        'models.undecided': '席位数待本次组队提案确认。',
        'parallel.live': '预估峰值未扣除宿主占用；实际派发以 DSH 剩余名额为准。',
        'home.cost': '多人协作和返工可能增加用量。',
        'home.limits': '项目上限 {agents} 人 · Token 预算 {tokens}',
        'home.noLimit': '不限',
        'home.over': '预计超出预算，请在进阶页核对用量。',
        'home.replace': '载入「{name}」将替换当前的分工、模型、锁定、预算和流程设置。构件偏好不变，保存后才生效。',
        'home.leave': '固定团队按模板安排人数，保留自定义设置。模型按所选策略分配，仍遵守项目人数、并发和 Token 预算。',
        'home.masterLimit': '大师团队满配需将项目上限设为至少 33 人。',
        'home.review': '确认切换到「{mode}」？',
        'home.fix': '检查设置',
        'home.saved': '已保存，下次建造时生效。',
        'team.pending': '正在估算岗位人数…',
        'team.unavailable': '暂时无法估算岗位人数。',
        'team.retry': '重新估算',
        'brief.discard': '关闭会丢失建造需求草稿。请先复制需要保留的内容。',
        'brief.discardTitle': '放弃建造需求草稿？',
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
        'mode.ask': '每次询问',
        'mode.energy': '单人建造',
        'mode.standard': '标准团队',
        'mode.premium': '精品团队',
        'mode.master': '大师团队',
        'mode.smart': 'AI 智能组队',
        'mode.custom': '自定义团队',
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
        'settings.discardHint': '点「取消」可返回工坊，在常用或进阶页保存后再关闭。',
        'settings.discardButton': '放弃更改并关闭',
        'sync.changed': '远端版本与本地不同，共 {count} 件。请先备份再更新。',
        'sync.linkedUrl': '此库实际同步地址（只读）',
        'sync.saved': '本地库已更新。',
        'sync.sent': '已上传到当前库关联的 GitHub 仓库。',
        'sync.same': '没有需要同步的变化。',
        'sync.reverted': '本机已恢复到所选版本，GitHub 未改变。',
        'sync.invalidUrl': '仓库地址需符合 https://github.com/owner/name.git',
        'settings.modeTitle': '运行模式',
        'settings.modeHint': '固定团队按模板安排人数。所有多人模式都使用所选模型策略，并遵守人数、并发和 Token 预算。',
        'settings.reuseTitle': '复用策略',
        'settings.reuseHint': '决定建筑零件从哪里来，不改变团队人数。',
        'settings.teamBoardHint': '无需开启 DSH 团队任务板。子智能体深度为 0 时，请选「单人建造」。',
        'team.zeroHint': '岗位填 0 表示不单独派 AI，由主管或相邻岗位顺带完成，不是限制。',
        'help.ask': '每次开工前再选模式。进阶页可对比当前设置下的团队用量。',
        'help.energy': '主管独立建造，不派其他 AI。适合小屋、试做和节省用量。',
        'help.standard': '满配 7 人，其中 4 人施工。适合日常建筑。',
        'help.premium': '满配 20 人，其中 9 人施工。适合需要分区协作的建筑群。',
        'help.master': '满配 33 人，其中 15 人施工。默认项目上限为 30 人，满配需手动调高。',
        'help.smart': '主管按本次需求推荐团队，你确认后再开工。沿用人数锁、模型分配策略和预算，不改自定义分工与管理方式。',
        'help.custom': '主管固定 1 人；按 5 个阶段自由填写各岗位人数，总人数可超过同时工作上限并自动分批。',
        'team.title': '自定义团队分工',
        'team.lead': '主管（固定 1 人）',
        'team.stage': '阶段',
        'team.stage.prepare': '准备', 'team.stage.design': '设计', 'team.stage.integrate': '融合',
        'team.stage.build': '施工', 'team.stage.review': '验收',
        'team.stageHint.prepare': '先摸清场地与参考，再动笔设计。',
        'team.stageHint.design': '每人一份独立草模，供比较和融合。',
        'team.stageHint.integrate': '汇总多份方案的优点，形成施工稿。',
        'team.stageHint.build': '按专业分工搭建主体、屋顶、室内与景观。',
        'team.stageHint.review': '多角度独立验收，也可以全部交给主管复核。',
        'team.planners': '场地规划', 'team.researchers': '建筑参考调研', 'team.designers': '方案设计',
        'team.integrators': '独立融合', 'team.builders': '主体建筑', 'team.roofers': '屋顶设计',
        'team.interiors': '室内设计', 'team.landscape': '园林景观', 'team.decorators': '细节装饰',
        'team.structural': '结构合理性验收', 'team.artistic': '建筑艺术性验收',
        'team.access': '玩家通行验收', 'team.reviewers': '用户需求符合度验收',
        'job.lead': '主管固定 1 人，负责拆任务、汇总成果和最终交付；比如 30 人项目里由这 1 位主管统筹全场。建议人数：小型 1 / 普通 1 / 大型 1（固定 1 人，建议不是限制）。',
        'job.planners': '先核对地形、留白和动线，例如给山地图书馆安排入口朝向和庭院位置；设 0 人时由主管负责。建议人数：小型 0–1 / 普通 1 / 大型 2（建议不是限制）。',
        'job.researchers': '查建筑风格与结构参考并整理成要点，例如收集温室的采光与钢架做法；设 0 人时由主管用本地资料处理，关闭「资料检索」时只查本地。建议人数：小型 0–1 / 普通 1 / 大型 2（建议不是限制）。',
        'job.designers': '每人画一份独立草模供比较，例如同时出几份图书馆外观让人挑；设 0 人时由主管单独建造，有子智能体时至少要 1 名设计师。建议人数：小型 1–2 / 普通 2–4 / 大型 4–6（建议不是限制）。',
        'job.integrators': '对照各组的成果，把合适的部分拼成一套方案。例如先统一两位规划师的道路方案，再协调屋顶和立面。0 人由主管负责；只比设计稿时至少要有两稿。建议人数：小型 0–1 / 普通 1–2 / 大型 2–3。',
        'job.builders': '按选定方案砌出墙体、楼板和承重结构，例如先立起三层图书馆的主框架；设 0 人时由主管完成主体。建议人数：小型 0–1 / 普通 1–2 / 大型 2–3（建议不是限制）。',
        'job.roofers': '专门处理屋顶造型与排水，例如给拱廊加上坡屋顶与檐口；设 0 人时由主管或施工岗位顺带完成。建议人数：小型 0 / 普通 1 / 大型 1–2（建议不是限制）。',
        'job.interiors': '布置房间内的楼梯、家具与照明，例如给阅览室摆书架和吊灯；设 0 人时由主管或施工岗位顺带完成。建议人数：小型 0 / 普通 1 / 大型 2（建议不是限制）。',
        'job.landscape': '设计庭院、道路、水景与绿化，例如给入口铺石阶并种树；设 0 人时由主管或施工岗位顺带完成。建议人数：小型 0 / 普通 1 / 大型 2（建议不是限制）。',
        'job.decorators': '补充门窗线条、栏杆和摆件等细部，例如给窗框加雕花；设 0 人时由主管或验收前统一补齐。建议人数：小型 0 / 普通 1 / 大型 2（建议不是限制）。',
        'job.structural': '检查承重、悬空与接地是否合理，例如确认楼梯每级都有支撑；设 0 人时由主管复核。建议人数：小型 0–1 / 普通 1 / 大型 1（建议不是限制）。',
        'job.artistic': '从比例、配色和观感挑问题，例如检查塔楼是否与整体协调；设 0 人时由主管复核。建议人数：小型 0 / 普通 1 / 大型 1–2（建议不是限制）。',
        'job.access': '走一遍门口、楼梯和房间确保玩家进得去，例如验证 2 格高通道不被梁挡住；设 0 人时由主管复核。建议人数：小型 0 / 普通 1 / 大型 1（建议不是限制）。',
        'job.reviewers': '对照你的建造需求逐项核对，例如确认「三层、拱廊、温室」都实现；设 0 人时由主管复核（旧版独立验收对应此岗）。建议人数：小型 0–1 / 普通 1 / 大型 1–2（建议不是限制）。',
        'team.count': '共 {used} / {limit} 人（含主管 1 人）',
        'team.stageCount': '本阶段 {count} 人',
        'team.excess': '含主管共 {used} 人，超过项目总人数 {limit} 人。请减少岗位人数，或把「项目总人数」调到至少 {used}。',
        'team.needSeats': '有子智能体时，「同时工作上限」至少为 2 人（含主管）。请调高该上限，或把各岗位都设为 0。',
        'team.needDraft': '团队至少要有 1 名方案设计师。只用主管时请把 13 个岗位都设为 0。',
        'team.needTwo': '融合师还没有可处理的成果。请选择有人的融合范围，或安排至少两稿并勾选方案设计。',
        'team.needScope': '「{role}」有多人竞争。请在「跨阶段融合 → 融合范围」勾选该岗位，或把该岗位改为分工。',
        'team.depth': '多人开工需要 DSH「设置 → 子智能体」中的最大递归深度至少为 1，无需开启团队任务板。',
        'team.needBatch': '单个阶段人数超过并发设置。请开启「自动分批」、提高并发或减少该阶段人数。',
        'team.reset': '改回自动分配', 'team.adjust': '请先按上方提示调整人数',
        'team.budgetHint': '手动分工时，方案数量与独立验收由岗位人数决定。返工 0–3 轮，0 表示不自动返工。',
        'team.autoHint': '自动分配时可设 1–4 稿。手动填写分工后，改由方案设计人数决定。返工 0–3 轮。',
        'team.example30': '填入 30 人示例',
        'team.example30Hint': '示例为 29 名助手和 1 名主管，保留已锁人数及现有上限。点岗位旁的「？」看例子；保存不会启动任务。',
        'team.recommendNote': '点岗位旁「？」可看通俗例子和小型 / 普通 / 大型建议人数；建议仅供参考，不是限制。',
        'team.researchOffNote': '「资料检索」已关闭：建筑参考调研岗位仅使用本地资料，不联网。',
        'team.fixLimit': '把项目总人数改为 {used}',
        'team.fixSeats': '把同时工作上限改为 2',
        'team.fixBatch': '开启自动分批',
        'team.fixZero': '清零全部分工',
        'team.counts': '共 {used} 人 · 准备 {p} · 设计 {d} · 融合 {i} · 施工 {b} · 验收 {r}',
        'team.onlySolo': '仅主管 1 人',
        'settings.projectLimit': '项目总人数（含主管）',
        'help.projectLimit': '整个项目最多可派多少人，含固定 1 位主管，范围 1–128；例如 30 人示例就是 29 个岗位加主管。',
        'settings.maxAgents': '同时工作上限（含主管）',
        'help.maxAgents': '自定义范围 1–128 人，含主管 1 人。实际可同时工作的人数还受宿主实时上限约束。',
        'settings.parallelMode': '并发档位',
        'parallelMode.custom': '自定义（含主管）',
        'parallelMode.save': '节省 · 4 个子智能体',
        'parallelMode.balanced': '均衡 · 8 个子智能体',
        'parallelMode.fast': '高速 · 16 个子智能体',
        'parallelMode.host': '宿主实时上限',
        'help.parallelMode': '只有自定义人数包含主管。其他档位限制同时工作的子智能体数量，实际并发由宿主按实时可用名额决定。',
        'settings.draftQuality': '首轮草稿精度',
        'draftQuality.quick': '快速 · 1.5 万方块',
        'draftQuality.standard': '标准 · 5 万方块',
        'draftQuality.fine': '精细 · 10 万方块',
        'draftQuality.high': '高精度 · 20 万方块',
        'help.draftQuality': '每份首轮设计稿的非空气方块数上限。草模可缩尺，不限制最终成品。',
        'settings.scheduling': '调度方式',
        'scheduling.dependencies': '按依赖补位',
        'scheduling.batch': '按批次执行',
        'help.scheduling': '按依赖补位：前置任务完成且有空位时继续派发。按批次执行：等当前批次结束再开始下一批。',
        'settings.autoBatch': '自动分批',
        'help.autoBatch': '人数超过并发上限时，允许按调度方式分批派发；关闭后超出上限会报错。',
        'settings.tokenBudget': 'Token 预算（0 为不限）',
        'help.tokenBudget': '本次任务的计划用量门槛，0 表示不限，范围 0–100000000；派发前按预估或实际累计（可用时）核对，预计超出仍可保存；不中断已开始的调用，也不是账单硬上限。',
        'settings.budgetTitle': '人数与用量预算',
        'settings.budgetNote': 'Token 预估来自后端按人数和阶段计算的计划值（含主管 6000，准备 2500/人、设计 8000/人、融合 4000/人、施工 6000/人、验收 3500/人，不含返工），仅供规划，不等于真实计费。',
        'settings.presets': '团队方案',
        'settings.presetName': '方案名称',
        'settings.presetSave': '保存为方案',
        'settings.presetLoad': '载入方案',
        'settings.presetDelete': '删除方案',
        'settings.presetEmpty': '还没有保存的团队方案',
        'settings.presetChoose': '先选择一个方案',
        'settings.presetLoaded': '已载入方案「{name}」，请点「保存设置」后生效。',
        'settings.presetDeleteTitle': '删除团队方案？',
        'settings.presetDeleteMessage': '确认删除方案「{name}」？不会影响已保存的设置和其他方案。',
        'settings.presetOverwriteTitle': '覆盖同名方案？',
        'settings.presetOverwriteMessage': '已有方案「{name}」。确认用当前团队配置覆盖它？',
        'settings.presetHint': '方案只保存团队配置和预算，不动构件库偏好；载入后仍需点「保存设置」。',
        'settings.modelToggle': '模型',
        'settings.modelCustom': '已指定模型',
        'settings.modelRefresh': '刷新模型目录',
        'settings.modelUnavailable': '没有可选的已授权模型。请先在 DSH 授权并刷新，或使用「跟随默认」。',
        'settings.modelExpired': '原选择已不可用，请清除或重新选择：',
        'settings.modelAvailable': '仅列出已授权模型。主管始终使用当前会话模型。',
        'settings.modelError': '模型目录读取失败：{message}。请刷新后重试。',
        'settings.modelClear': '清除此项',
        'mgmt.title': '主管管理方式',
        'mgmt.hint': '这里设置自定义团队的管理方式。AI 智能组队始终由主管推荐、你来确认，不改这里的选择。',
        'mgmt.mode.auto': 'AI 全权管理',
        'mgmt.mode.assisted': 'AI 推荐 · 我确认',
        'mgmt.mode.manual': '固定分工（手动）',
        'mgmt.help.auto': '主管按需求提议人数，遵守预算和人数锁。模型另按「模型分配」设置。',
        'mgmt.help.assisted': '主管给出建议后先展示团队，等你确认才开工；硬预算与锁同样必须尊重。',
        'mgmt.help.manual': '主管按下方分工表执行，不更改人数。模型另按「模型分配」设置。',
        'mgmt.more': '权限与项目调整',
        'mgmt.routeOn': '自动选模：开（限授权模型）',
        'mgmt.routeOff': '自动选模：关',
        'mgmt.locks': '已锁 {counts} 项人数 · {models} 项模型',
        'mgmt.countLock': '锁定人数',
        'mgmt.countUnlock': '解锁人数',
        'mgmt.countLockHint': '锁定后主管建议不会改动此人数；填 0 表示不单独派 AI，由主管或相邻岗位顺带完成。',
        'mgmt.countUnlockHint': '人数未锁定，主管在 auto / assisted 模式下可按需求提议调整。',
        'mgmt.modelLock': '锁定模型',
        'mgmt.modelUnlock': '解锁模型',
        'mgmt.modelLockHint': '锁定后主管不会替此岗位换模型；未指定模型时就是锁「跟随 DSH」。',
        'mgmt.modelUnlockHint': '自动选模时，主管可为未锁定岗位选择已授权模型。',
        'mgmt.modelLockedFollow': '已锁：跟随 DSH',
        'mgmt.modelLockedCustom': '已锁模型',
        'mgmt.autoModels': '允许主管自动选模',
        'mgmt.help.autoModels': '只从已授权模型里为未锁定岗位选模，不更改已指定席位。',
        'mgmt.dynamic': '允许项目调整',
        'mgmt.help.dynamic': '开工后可为未派发的后续工作调整人手；已派发、已完成和在途工作不会改动。',
        'mgmt.addRoles': '允许中途启用 0 人岗位',
        'mgmt.help.addRoles': '关闭时主管不能临时把原本 0 人的岗位拉进项目；开启仍需遵守预算。',
        'mgmt.askBudget': '超预算时询问我',
        'mgmt.help.askBudget': '预计超出预算时询问或停下，绝不会不打招呼直接放行。',
        'mgmt.showPlan': '附上组队理由和用量预估',
        'mgmt.help.showPlan': '多人项目始终先展示名单并单独确认分工。关闭只省略额外说明，不会跳过确认。',
        'mgmt.suggestTitle': '按规模填建议人数',
        'mgmt.small': '小型建议', 'mgmt.normal': '普通建议', 'mgmt.large': '大型建议',
        'mgmt.help.sizes': '建议仅供参考。已锁人数和预算不会改变，超出时请先调整。',
        'mgmt.previewNote': '这里按当前表格预估。开工前，主管会结合你的建筑需求重新提案，保留你锁定的项目。',
        'fusion.all': '全选 9 项',
        'fusion.title': '跨阶段融合',
        'fusion.hint': '独立融合师在准备、设计、施工、验收阶段汇总多份成果；填 0 人时由主管自己处理，不产生额外费用。',
        'fusion.mode.auto': '主管判断',
        'fusion.mode.always': '全部启用',
        'fusion.mode.conflicts': '仅分歧时',
        'fusion.help.auto': '由主管按任务复杂度决定哪些阶段需要融合。',
        'fusion.help.always': '所有已勾选且有产出的阶段都启用独立融合。',
        'fusion.help.conflicts': '只在出现多份方案或明显分歧时启用融合。',
        'fusion.scopesTitle': '融合范围（9 项跨阶段）',
        'fusion.scope.planners': '场地规划', 'fusion.scope.researchers': '建筑参考调研',
        'fusion.scope.designers': '方案设计', 'fusion.scope.builders': '主体建筑',
        'fusion.scope.roofers': '屋顶设计', 'fusion.scope.interiors': '室内设计',
        'fusion.scope.landscape': '园林景观', 'fusion.scope.decorators': '细节装饰',
        'fusion.scope.review': '全部验收岗位',
        'fusion.scopeHelp': '勾选需要独立融合师汇总的岗位产出；默认仅「方案设计」。',
        'fusion.reusePanel': '复用同一组融合师',
        'fusion.help.reusePanel': '开启时后续阶段沿用同一组融合师；关闭时会在项目总人数之外另计额外席位。',
        'fusion.keepDecisions': '跨阶段传递设计规范',
        'fusion.help.keepDecisions': '把已定下的风格与尺寸规范带到后续阶段，减少返工。',
        'fusion.askConflict': '重大分歧询问我',
        'fusion.help.askConflict': '关闭也不会忽略审核否决和你手动选定的方案。',
        'fusion.collabTitle': '按岗位协作策略',
        'fusion.collabHint': '未选择时用默认：规划/屋顶/室内/园林=混合，调研/主体/装饰=分工，设计=竞争。',
        'fusion.collab.split': '分工', 'fusion.collab.compete': '竞争', 'fusion.collab.hybrid': '混合',
        'fusion.help.split': '各岗位各管一段，成果直接拼合，省时省用量。',
        'fusion.help.compete': '同一岗位多人各出方案再比较择优，适合关键造型。',
        'fusion.help.hybrid': '先分工再由融合师择优统一，兼顾速度与质量。',
        'fusion.collabDefault': '默认：{name}',
        'estimate.title': '用量预估',
        'estimate.proposal': '待主管按需求提案，确认后开工。',
        'estimate.fixed': '当前 {people} 人 · 施工 {construction} 人',
        'estimate.reduced': '已按当前设置缩减（满配 {target} 人）',
        'estimate.limits': '项目 {people} 人 / 并发 {cap} / 预算 {tokens}',
        'estimate.custom': '当前自定义团队',
        'estimate.batches': '分批 {count} 批',
        'estimate.peak': '峰值 {count} 人（含主管）',
        'estimate.peakV14': '估算峰值 {count} 人（含主管）',
        'estimate.extraSeats': '额外席位 {count} 人（融合师不复用时）',
        'estimate.extraCalls': '跨阶段融合派次 {count} 人次',
        'estimate.localExtra': '本地预估，实际以开工计划为准',
        'estimate.tokens': '预估 {count} Token',
        'estimate.cost.low': '低', 'estimate.cost.medium': '中',
        'estimate.cost.high': '高', 'estimate.cost.veryHigh': '很高',
        'estimate.exceed': '预计超出 Token 预算，仍可保存；派发前会按预估或实际累计（可用时）核对，不中断已开始的调用，也不是账单硬上限。',
        'estimate.error': '预估失败：{message}。请检查人数、并发与预算设置后重试。',
        'estimate.stageBatches': '准备 {prepare} · 设计 {design} · 融合 {integrate} · 施工 {build} · 验收 {review} 批',
        'help.mixed': '有合适的就用，没有就原创。通常不必手动选用。',
        'help.reuse': '先找兼容构件，尽量减少重复设计。没有合适的再原创。',
        'help.original': '从头设计，不调用已有构件。收藏和选用清单不会丢失。',
        'help.specified': '只从已选用清单取现成构件。收藏不等于选用。',
        'help.noneSelected': '还没有选用构件。请先到「构件库」点卡片上的「选用」。',
        'help.auto': '由 AI 对照需求选方案，你仍需确认开工。',
        'help.manual': '先看同视角草模，再由你决定采用哪一稿。多稿对比可选精品团队或大师团队。',
        'help.numbers': '返工 0–3 轮，0 表示不自动返工。',
        'help.fixed': '固定团队按模板分工。关闭资料检索或独立验收会裁减相应岗位。',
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
        'tab.home': 'Basics',
        'tab.settings': 'Advanced',
        'tab.browse': 'Browse',
        'home.start': 'New session → 建筑生成',
        'home.guide': 'Close the workshop, choose this preset in a new session and describe your build. Saving does not start a build.',
        'home.mode': 'Build mode',
        'home.selection': 'Pick the design',
        'home.auto': 'Let AI pick',
        'home.manual': 'I’ll pick',
        'home.reuse': 'Components',
        'home.original': 'Design from scratch',
        'home.more': 'Roles, models, budget & presets',
        'home.team': 'Role counts',
        'home.custom': 'Choose Custom team to edit individual role counts.',
        'home.modelPolicy': 'Model assignment',
        'modelPolicy.default': 'Follow default',
        'modelPolicy.auto': 'AI selection',
        'modelPolicy.quality': 'Quality first',
        'modelPolicy.speed': 'Speed first',
        'modelPolicy.economy': 'Cost first',
        'modelPolicy.manual': 'Manual',
        'policyHelp.default': 'All subagents use the DSH default. Saved role and seat choices and model locks are kept but not applied.',
        'policyHelp.auto': 'The lead selects authorized models by task, respecting seat overrides and role model locks.',
        'policyHelp.quality': 'Prioritize task quality, possibly at higher cost or latency. Seat overrides and model locks still apply.',
        'policyHelp.speed': 'Favor faster responses without guaranteeing runtime. Seat overrides and model locks still apply.',
        'policyHelp.economy': 'Favor lower costs without guaranteeing the lowest price. Seat overrides and model locks still apply.',
        'policyHelp.manual': 'Assign roles or individual seats in Advanced. Seat choices override role choices; other seats follow DSH.',
        'models.disabled': 'Auto selection is off. Enable it under Model assignment in Advanced.',
        'models.confirm': 'This policy needs permission to choose authorized models. Enable auto selection as well? Seat assignments and role model locks are kept.',
        'models.role': 'Role',
        'models.all': 'Entire role',
        'models.one': 'One seat',
        'models.number': 'Seat number (1–127)',
        'models.inherit': 'Unassigned · use policy',
        'models.override': 'Seat choices override role choices. Numbers start at 1. Unused seats retain their settings without adding agents.',
        'models.inspect': 'Review assignments ({count})',
        'models.check': 'Inspect or change…',
        'models.invalid': '{count} assignments are missing from the authorized catalog. See Review assignments.',
        'models.mark': 'Unavailable',
        'models.current': 'Current plan: {count} seats for this role.',
        'models.idle': 'Seat {seat} saves a preference only; it will not run this time.',
        'models.undecided': 'Seat counts depend on the next team proposal.',
        'parallel.live': 'Estimated peaks exclude other host activity. Launches use only available DSH slots.',
        'home.cost': 'More agents and rework can increase usage.',
        'home.limits': 'Up to {agents} agents · Token budget: {tokens}',
        'home.noLimit': 'unlimited',
        'home.over': 'Over the estimated budget. Check usage in Advanced.',
        'home.replace': 'Loading “{name}” replaces the current roles, models, locks, budget and workflow settings. Component preferences stay intact. Save to apply.',
        'home.leave': 'Fixed teams use template counts and keep your custom settings. Your model policy, project, concurrency and token limits still apply.',
        'home.masterLimit': 'A full Master team needs a project limit of at least 33.',
        'home.review': 'Switch to {mode}?',
        'home.fix': 'Check settings',
        'home.saved': 'Settings saved for your next build.',
        'team.pending': 'Estimating role counts…',
        'team.unavailable': 'Role counts are unavailable.',
        'team.retry': 'Retry estimate',
        'brief.discard': 'Closing will discard the build brief. Copy anything you want to keep first.',
        'brief.discardTitle': 'Discard the draft brief?',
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
        'mode.ask': 'Ask every time',
        'mode.energy': 'Solo build',
        'mode.standard': 'Standard team',
        'mode.premium': 'Premium team',
        'mode.master': 'Master team',
        'mode.smart': 'AI team setup',
        'mode.custom': 'Custom team',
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
        'settings.modeHint': 'Fixed teams use template counts. All delegated teams use your model policy and respect project, concurrency and token limits.',
        'settings.reuseTitle': 'Reuse strategy',
        'settings.reuseHint': 'Independent of mode; controls component reuse',
        'settings.teamBoardHint': 'The DSH team board is optional. Choose Solo build if subagent depth is 0.',
        'team.zeroHint': '0 means no separate AI for this role — the lead or a neighbouring role covers it. It is not a cap.',
        'help.ask': 'Decide before each project. Compare estimates under your current limits in Advanced.',
        'help.energy': 'One lead, no delegation. For small builds and lower usage.',
        'help.standard': 'Full team: 7 agents, including 4 builders. For everyday builds.',
        'help.premium': 'Full team: 20 agents, including 9 builders. For coordinated work across zones.',
        'help.master': 'Full team: 33 agents, including 15 builders. Raise the default project limit of 30 manually for a full team.',
        'help.smart': 'The lead proposes a team for your approval. Count locks, model policy and budget carry over without changing custom roles or management.',
        'help.custom': 'One fixed lead; fill in each role across five stages. Total agents may exceed the concurrent limit and run in automatic batches.',
        'team.title': 'Custom team allocation',
        'team.lead': 'Lead (fixed 1)',
        'team.stage': 'Stage',
        'team.stage.prepare': 'Prepare', 'team.stage.design': 'Design', 'team.stage.integrate': 'Integrate',
        'team.stage.build': 'Build', 'team.stage.review': 'Review',
        'team.stageHint.prepare': 'Survey the site and references before drafting.',
        'team.stageHint.design': 'One independent draft each, for comparison and merging.',
        'team.stageHint.integrate': 'Combine the strengths of several drafts into the build plan.',
        'team.stageHint.build': 'Split construction into structure, roof, interiors and grounds.',
        'team.stageHint.review': 'Independent checks from several angles, or leave them all to the lead.',
        'team.planners': 'Site planning', 'team.researchers': 'Architecture research', 'team.designers': 'Design',
        'team.integrators': 'Integration', 'team.builders': 'Main structure', 'team.roofers': 'Roofing',
        'team.interiors': 'Interiors', 'team.landscape': 'Landscaping', 'team.decorators': 'Fine details',
        'team.structural': 'Structural review', 'team.artistic': 'Artistic review',
        'team.access': 'Player access review', 'team.reviewers': 'Brief compliance review',
        'job.lead': 'The lead is always 1 and coordinates tasks, merges results and delivers; for example, in a 30-agent project this one lead coordinates everyone. Suggested: small 1 / normal 1 / large 1 (fixed at 1; suggestions, not limits).',
        'job.planners': 'Checks terrain, open space and circulation, e.g. placing the entrance and courtyard of a hillside library; at 0 the lead does it. Suggested: small 0–1 / normal 1 / large 2 (suggestions, not limits).',
        'job.researchers': 'Gathers style and structural references, e.g. greenhouse glazing and framing; at 0 the lead uses local material (research off keeps it offline). Suggested: small 0–1 / normal 1 / large 2 (suggestions, not limits).',
        'job.designers': 'Draws one independent draft each for comparison, e.g. several library concepts to choose from; at 0 the lead builds solo, and any delegated team needs at least 1 designer. Suggested: small 1–2 / normal 2–4 / large 4–6 (suggestions, not limits).',
        'job.integrators': 'Reconcile work across stages, e.g. combine two site plans, then align roofs and façades. Zero delegates to the lead. Design-only integration needs two drafts. Suggested: small 0–1 / normal 1–2 / large 2–3.',
        'job.builders': 'Builds walls, floors and structure from the chosen draft, e.g. the three-storey library shell; at 0 the lead builds it. Suggested: small 0–1 / normal 1–2 / large 2–3 (suggestions, not limits).',
        'job.roofers': 'Shapes roofs and drainage, e.g. pitched roofs and eaves over an arcade; at 0 the lead or builders handle it. Suggested: small 0 / normal 1 / large 1–2 (suggestions, not limits).',
        'job.interiors': 'Arranges interior stairs, furniture and lighting, e.g. shelves and lamps in a reading room; at 0 the lead or builders handle it. Suggested: small 0 / normal 1 / large 2 (suggestions, not limits).',
        'job.landscape': 'Designs courtyards, paths, water and greenery, e.g. stone steps and trees at the entrance; at 0 the lead or builders handle it. Suggested: small 0 / normal 1 / large 2 (suggestions, not limits).',
        'job.decorators': 'Adds fine details like trim, railings and props, e.g. carved window frames; at 0 the lead or a final pass fills them in. Suggested: small 0 / normal 1 / large 2 (suggestions, not limits).',
        'job.structural': 'Checks load, floating blocks and grounding, e.g. that every stair step is supported; at 0 the lead reviews. Suggested: small 0–1 / normal 1 / large 1 (suggestions, not limits).',
        'job.artistic': 'Reviews proportion, palette and visual harmony, e.g. whether the tower fits the whole; at 0 the lead reviews. Suggested: small 0 / normal 1 / large 1–2 (suggestions, not limits).',
        'job.access': 'Walks entrances, stairs and rooms to confirm players can pass, e.g. a 2-block-high doorway is clear; at 0 the lead reviews. Suggested: small 0 / normal 1 / large 1 (suggestions, not limits).',
        'job.reviewers': 'Checks the build against your brief, e.g. three floors, arcade and conservatory all present; at 0 the lead reviews (maps to the old independent review role). Suggested: small 0–1 / normal 1 / large 1–2 (suggestions, not limits).',
        'team.count': '{used} / {limit} agents including the lead',
        'team.stageCount': '{count} agents in this stage',
        'team.excess': '{used} agents including the lead exceed the project limit of {limit}. Reduce assignments or raise Project total to at least {used}.',
        'team.needSeats': 'With subagents, the concurrent limit must be at least 2 (including the lead). Raise it, or set every role to 0.',
        'team.needDraft': 'A delegated team needs at least one designer. For solo builds, set all 13 roles to 0.',
        'team.needTwo': 'Select a scope with contributors, or enable design integration with at least two drafts.',
        'team.needScope': 'Multiple {role} entries compete. Include this role in cross-stage integration scope or switch to split work.',
        'team.depth': 'For multiple agents, set maximum depth to at least 1 in DSH Settings → Subagents. The team board is optional.',
        'team.needBatch': 'A stage exceeds the requested concurrency. Enable Auto batching, raise concurrency or reduce that stage.',
        'team.reset': 'Back to automatic', 'team.adjust': 'Fix the allocation above first',
        'team.budgetHint': 'Manual assignments determine drafts and independent review. Rework: 0–3 rounds; zero disables automatic rework.',
        'team.autoHint': 'Choose 1–4 drafts for automatic allocation. Manual assignments use the number of designers instead. Rework: 0–3 rounds.',
        'team.example30': 'Fill 30-agent example',
        'team.example30Hint': 'Example: 29 helpers and 1 lead. Locked counts and current limits stay intact. Click ? for examples. Saving starts no tasks.',
        'team.recommendNote': 'Click ? beside each role for a plain example and small / normal / large suggested counts; suggestions are not limits.',
        'team.researchOffNote': 'Research is off: the architecture research role uses local material only, with no network lookup.',
        'team.fixLimit': 'Set project total to {used}',
        'team.fixSeats': 'Set concurrent limit to 2',
        'team.fixBatch': 'Enable auto batching',
        'team.fixZero': 'Clear all roles',
        'team.counts': '{used} agents · Prepare {p} · Design {d} · Integrate {i} · Build {b} · Review {r}',
        'team.onlySolo': 'Lead only (1)',
        'settings.projectLimit': 'Project total (incl. lead)',
        'help.projectLimit': 'Maximum people for the whole project including the fixed lead, 1–128; e.g. the 30-agent example is 29 roles plus the lead.',
        'settings.maxAgents': 'Concurrent limit (incl. lead)',
        'help.maxAgents': 'Custom limit: 1–128 people, including the lead. Live host capacity may reduce actual concurrency.',
        'settings.parallelMode': 'Concurrency',
        'parallelMode.custom': 'Custom (incl. lead)',
        'parallelMode.save': 'Save · 4 subagents',
        'parallelMode.balanced': 'Balanced · 8 subagents',
        'parallelMode.fast': 'Fast · 16 subagents',
        'parallelMode.host': 'Live host limit',
        'help.parallelMode': 'Only Custom includes the lead. Other presets limit concurrent subagents. The host determines actual concurrency based on live capacity.',
        'settings.draftQuality': 'First-round drafts',
        'draftQuality.quick': 'Quick · 15k blocks',
        'draftQuality.standard': 'Standard · 50k blocks',
        'draftQuality.fine': 'Fine · 100k blocks',
        'draftQuality.high': 'High · 200k blocks',
        'help.draftQuality': 'Non-air block limit per first-round draft. Drafts can be scaled down. The final build is not limited by this setting.',
        'settings.scheduling': 'Scheduling',
        'scheduling.dependencies': 'By dependency',
        'scheduling.batch': 'By batch',
        'help.scheduling': 'By dependency: start ready tasks as slots open. By batch: wait for the current batch to finish before starting the next.',
        'settings.autoBatch': 'Auto batching',
        'help.autoBatch': 'Allow the scheduler to split work when a stage exceeds concurrency. Turning this off reports an error instead.',
        'settings.tokenBudget': 'Token budget (0 = unlimited)',
        'help.tokenBudget': 'Planned usage threshold for this task, 0 for unlimited, 0–100000000. Checked before dispatch against the estimate or actual usage when available; it does not stop in-flight calls and is not a billing cap.',
        'settings.budgetTitle': 'Capacity & token budget',
        'settings.budgetNote': 'Token estimates come from the backend plan based on headcount and stages (lead 6000, prepare 2500/agent, design 8000/agent, integrate 4000/agent, build 6000/agent, review 3500/agent; rework excluded). Planning guide only, not actual billing.',
        'settings.presets': 'Team presets',
        'settings.presetName': 'Preset name',
        'settings.presetSave': 'Save preset',
        'settings.presetLoad': 'Load preset',
        'settings.presetDelete': 'Delete preset',
        'settings.presetEmpty': 'No team presets saved yet',
        'settings.presetChoose': 'Select a preset first',
        'settings.presetLoaded': 'Loaded preset “{name}”. Click Save settings to apply.',
        'settings.presetDeleteTitle': 'Delete team preset?',
        'settings.presetDeleteMessage': 'Delete preset “{name}”? Saved settings and other presets are unaffected.',
        'settings.presetOverwriteTitle': 'Overwrite existing preset?',
        'settings.presetOverwriteMessage': 'A preset named “{name}” already exists. Replace it with the current team configuration?',
        'settings.presetHint': 'Presets store only team configuration and budget, not library preferences; loading still requires Save settings.',
        'settings.modelToggle': 'Model',
        'settings.modelCustom': 'Custom model set',
        'settings.modelRefresh': 'Refresh model list',
        'settings.modelUnavailable': 'No authorized models available. Grant access in DSH and refresh, or choose Follow default.',
        'settings.modelExpired': 'Unavailable. Clear or replace this selection: ',
        'settings.modelAvailable': 'Only authorized models are listed. The lead always uses the session model.',
        'settings.modelError': 'Could not read model catalog: {message}. Refresh to retry.',
        'settings.modelClear': 'Clear selection',
        'mgmt.title': 'Supervisor management',
        'mgmt.hint': 'Set management for your custom team. AI team setup always asks you to confirm the proposal and leaves this choice unchanged.',
        'mgmt.mode.auto': 'AI manages',
        'mgmt.mode.assisted': 'AI proposes · I confirm',
        'mgmt.mode.manual': 'Fixed allocation (manual)',
        'mgmt.help.auto': 'The lead proposes headcounts within your budgets and count locks. Model assignment is configured separately.',
        'mgmt.help.assisted': 'The supervisor proposes a team and waits for your confirmation before starting; hard budgets and locks still apply.',
        'mgmt.help.manual': 'The lead keeps your role counts. Model assignment is configured separately.',
        'mgmt.more': 'Authority & project adjustments',
        'mgmt.routeOn': 'Auto model: on (authorized only)',
        'mgmt.routeOff': 'Auto model: off',
        'mgmt.locks': '{counts} headcount locks · {models} model locks',
        'mgmt.countLock': 'Lock headcount',
        'mgmt.countUnlock': 'Unlock headcount',
        'mgmt.countLockHint': 'Locked counts are never changed by supervisor proposals. 0 means no separate AI for this role — the lead or a neighbouring role covers it.',
        'mgmt.countUnlockHint': 'Count is unlocked; supervisor may propose changes in Auto / Assisted mode.',
        'mgmt.modelLock': 'Lock model',
        'mgmt.modelUnlock': 'Unlock model',
        'mgmt.modelLockHint': 'The supervisor will not replace this role\'s model. With no model chosen, this locks Follow DSH.',
        'mgmt.modelUnlockHint': 'Automatic selection can assign authorized models to unlocked roles.',
        'mgmt.modelLockedFollow': 'Locked: Follow DSH',
        'mgmt.modelLockedCustom': 'Model locked',
        'mgmt.autoModels': 'Allow supervisor auto model choice',
        'mgmt.help.autoModels': 'Chooses authorized models for unlocked roles without changing seat overrides.',
        'mgmt.dynamic': 'Allow project adjustments',
        'mgmt.help.dynamic': 'Allows adjusting headcount for undispatched later work after start; dispatched, finished and in-flight work is unchanged.',
        'mgmt.addRoles': 'Allow enabling 0-headcount roles',
        'mgmt.help.addRoles': 'When off, the supervisor cannot add a role that started at 0; budgets still apply when on.',
        'mgmt.askBudget': 'Ask when over budget',
        'mgmt.help.askBudget': 'Asks or stops when a plan would exceed your budget; it never proceeds silently over budget.',
        'mgmt.showPlan': 'Include rationale and usage estimate',
        'mgmt.help.showPlan': 'Team projects always show the roster and ask for separate approval. Turning this off hides only the extra explanation.',
        'mgmt.suggestTitle': 'Fill suggestions by project size',
        'mgmt.small': 'Small', 'mgmt.normal': 'Normal', 'mgmt.large': 'Large',
        'mgmt.help.sizes': 'Suggested numbers do not change locks or budgets. Adjust excess seats before saving.',
        'mgmt.previewNote': 'These are estimates for the current form. The lead will tailor a project proposal while keeping your locks.',
        'fusion.all': 'Select all 9',
        'fusion.title': 'Cross-stage fusion',
        'fusion.hint': 'Independent integrators merge outputs across prepare, design, build and review; with 0 integrators the lead handles it at no extra cost.',
        'fusion.mode.auto': 'Supervisor decides',
        'fusion.mode.always': 'Always',
        'fusion.mode.conflicts': 'On conflicts only',
        'fusion.help.auto': 'The supervisor decides which phases need fusion based on the task.',
        'fusion.help.always': 'Every selected phase with output gets independent fusion.',
        'fusion.help.conflicts': 'Fusion runs only when multiple drafts or major disagreements appear.',
        'fusion.scopesTitle': 'Fusion scopes (9 cross-stage)',
        'fusion.scope.planners': 'Site planning', 'fusion.scope.researchers': 'Architecture research',
        'fusion.scope.designers': 'Design', 'fusion.scope.builders': 'Main structure',
        'fusion.scope.roofers': 'Roofing', 'fusion.scope.interiors': 'Interiors',
        'fusion.scope.landscape': 'Landscaping', 'fusion.scope.decorators': 'Fine details',
        'fusion.scope.review': 'All review roles',
        'fusion.scopeHelp': 'Select which role outputs need independent integrators; defaults to Design only.',
        'fusion.reusePanel': 'Reuse one integrator panel',
        'fusion.help.reusePanel': 'Reuse the same integrators in later phases; turning it off adds extra seats beyond the project total.',
        'fusion.keepDecisions': 'Carry decisions across phases',
        'fusion.help.keepDecisions': 'Pass agreed style and dimension rules forward to reduce rework.',
        'fusion.askConflict': 'Ask on major conflicts',
        'fusion.help.askConflict': 'Turning this off still respects review rejections and your manual selections.',
        'fusion.collabTitle': 'Collaboration strategy by role',
        'fusion.collabHint': 'Defaults when unset: planning/roofing/interiors/landscape=hybrid, research/builders/decorators=split, design=compete.',
        'fusion.collab.split': 'Split', 'fusion.collab.compete': 'Compete', 'fusion.collab.hybrid': 'Hybrid',
        'fusion.help.split': 'Each role handles its own section; outputs are joined directly to save time and tokens.',
        'fusion.help.compete': 'Multiple agents in one role draft alternatives to compare and pick the best.',
        'fusion.help.hybrid': 'Split first, then integrators reconcile the best parts for speed and quality.',
        'fusion.collabDefault': 'Default: {name}',
        'estimate.title': 'Usage estimate',
        'estimate.proposal': 'Awaiting a proposal based on your brief. Confirm before work starts.',
        'estimate.fixed': 'Current: {people} agents · {construction} builders',
        'estimate.reduced': 'Reduced by current settings (full team: {target})',
        'estimate.limits': 'Project {people} / Concurrent {cap} / Budget {tokens}',
        'estimate.custom': 'Current custom team',
        'estimate.batches': '{count} batches',
        'estimate.peak': 'Peak {count} agents (incl. lead)',
        'estimate.peakV14': 'Estimated peak {count} agents (incl. lead)',
        'estimate.extraSeats': '{count} extra seats (non-reused integrators)',
        'estimate.extraCalls': '{count} integrator dispatches across phases',
        'estimate.localExtra': 'local preview; launch plan is authoritative',
        'estimate.tokens': '~{count} tokens',
        'estimate.cost.low': 'Low', 'estimate.cost.medium': 'Medium',
        'estimate.cost.high': 'High', 'estimate.cost.veryHigh': 'Very high',
        'estimate.exceed': 'Estimated usage exceeds the token budget. You can still save; it is checked before dispatch against the estimate or actual usage when available, without stopping in-flight calls or capping billing.',
        'estimate.error': 'Estimate failed: {message}. Check headcount, concurrency and budget, then retry.',
        'estimate.stageBatches': 'Prepare {prepare} · Design {design} · Integrate {integrate} · Build {build} · Review {review} batches',
        'help.mixed': 'Reuse suitable parts and design the rest. No manual selection required.',
        'help.reuse': 'Look for compatible parts first; design new ones as needed.',
        'help.original': 'Design from scratch without library components.',
        'help.specified': 'Only use selected components. Favorites do not count.',
        'help.noneSelected': 'Click Use on a component card first.',
        'help.auto': 'AI picks a proposal after you approve the project.',
        'help.manual': 'Pick from previews. Choose a Premium or Master team for multiple drafts.',
        'help.numbers': 'Rework: 0–3 rounds. Zero disables automatic rework.',
        'help.fixed': 'Fixed teams use templates. Disabling research or independent review removes the corresponding roles.',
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
.mcb-helpWrap{position:relative;display:inline-flex;align-items:center;vertical-align:middle;margin-left:5px}
.mcb-helpBtn{display:inline-grid;place-items:center;width:18px;height:18px;flex:none;padding:0;border:1px solid var(--dsw-alias-border-l2);border-radius:50%;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:11px;font-weight:700;line-height:1;cursor:help}
.mcb-helpBtn:hover,.mcb-helpBtn[data-open]{border-color:var(--dsw-alias-brand-primary);color:var(--dsw-alias-brand-primary);background:color-mix(in srgb,var(--dsw-alias-brand-primary) 12%,var(--dsw-alias-bg-layer-2))}
.mcb-helpBtn:focus-visible{outline:2px solid var(--dsw-alias-brand-primary);outline-offset:2px}
.mcb-helpPop{position:fixed;z-index:40;box-sizing:border-box;max-width:400px;padding:10px 12px;border:1px solid var(--dsw-alias-border-l2);border-radius:10px;background:var(--dsw-alias-bg-overlay);color:var(--dsw-alias-label-primary);box-shadow:var(--dsw-elevation-prominent);font-size:12px;font-weight:400;line-height:1.6;overflow-wrap:anywhere}
.mcb-teamPanel{display:flex;flex-direction:column;gap:11px}
.mcb-teamHead{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.mcb-leadRow{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 11px;border:1px solid var(--dsw-alias-border-l1);border-radius:9px;background:var(--dsw-alias-bg-base);font-size:12.5px}
.mcb-leadFixed{padding:2px 9px;border:1px solid var(--dsw-alias-border-l1);border-radius:999px;background:var(--dsw-alias-bg-layer-2);color:var(--dsw-alias-label-secondary);font-size:11.5px;white-space:nowrap}
.mcb-stageBlock{padding:10px 12px;border:1px solid var(--dsw-alias-border-l1);border-radius:10px;background:var(--dsw-alias-bg-base)}
.mcb-stageHead{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.mcb-stageBlock[data-open=false] .mcb-stageHead{margin-bottom:0}
.mcb-stageBlock[data-open=true] .mcb-stageHead{margin-bottom:7px}
.mcb-stageName{font-size:12.5px;font-weight:650}
.mcb-stageRoles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:8px 14px}
.mcb-roleRow{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}
.mcb-roleName{display:flex;align-items:center;min-width:0;font-size:12.5px}
.mcb-roleNum{width:74px;flex:none;text-align:center;padding:5px 6px}
.mcb-roleTools{display:flex;align-items:center;gap:4px;flex:none}
.mcb-lockBtn{display:inline-grid;place-items:center;width:26px;min-height:26px;padding:0;flex:none;border:1px solid var(--dsw-alias-border-l1);border-radius:7px;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-secondary);cursor:pointer}
.mcb-lockBtn:hover:not(:disabled){border-color:var(--dsw-alias-border-l2);color:var(--dsw-alias-label-primary)}
.mcb-lockBtn[data-active]{border-color:var(--dsw-alias-brand-primary);background:color-mix(in srgb,var(--dsw-alias-brand-primary) 14%,var(--dsw-alias-bg-base));color:var(--dsw-alias-brand-primary)}
.mcb-collapseBtn{display:inline-flex;align-items:center;gap:5px;padding:3px 7px;border:0;border-radius:7px;background:transparent;color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:11.5px;cursor:pointer}
.mcb-collapseBtn:hover{background:var(--dsw-alias-interactive-bg-hover);color:var(--dsw-alias-label-primary)}
.mcb-collapseBtn svg{transition:transform .15s}
.mcb-collapseBtn[aria-expanded=false] svg{transform:rotate(-90deg)}
.mcb-collapseBody{display:flex;flex-direction:column;gap:10px;padding-top:10px;border-top:1px solid var(--dsw-alias-border-l1)}
.mcb-stageHead .mcb-collapseBtn{margin-left:-4px}
.mcb-scopeGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:7px}
.mcb-scopeBtn{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:7px 9px;border:1px solid var(--dsw-alias-border-l1);border-radius:8px;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:12px;text-align:left;cursor:pointer}
.mcb-scopeBtn:hover{border-color:var(--dsw-alias-border-l2);color:var(--dsw-alias-label-primary)}
.mcb-scopeBtn[data-active]{border-color:var(--dsw-alias-brand-primary);background:color-mix(in srgb,var(--dsw-alias-brand-primary) 12%,var(--dsw-alias-bg-base));color:var(--dsw-alias-label-primary);font-weight:600}
.mcb-collabGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:8px 12px}
.mcb-collabRow{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px}
.mcb-collabRow .mcb-select{width:auto;min-width:112px;flex:none}
.mcb-lockBadges{display:flex;gap:6px;flex-wrap:wrap}
.mcb-suggestRow{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.mcb-modelBtn{min-height:25px;padding:2px 7px;font-size:11px}
.mcb-modelFields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:8px;align-items:end}
.mcb-modelFields>*{min-width:0}
.mcb-modelFields .mcb-label{margin:0}
.mcb-modelFields .mcb-label>*{margin-top:5px}
.mcb-presetBar{display:flex;align-items:flex-end;gap:8px;flex-wrap:wrap}
.mcb-presetPick,.mcb-presetName{flex:1;min-width:170px;max-width:270px}
.mcb-budgetGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(160px,100%),1fr));gap:10px}
.mcb-settingsGrid>*{flex-shrink:0}
.mcb-input.mcb-roleNum{width:74px}
.mcb-estimateDetails{display:flex;flex-direction:column;gap:3px;margin-top:8px;padding:8px 10px;border-radius:8px;background:var(--dsw-alias-bg-layer-2);font-size:11.5px;line-height:1.55}
.mcb-estimateBlock+.mcb-estimateBlock{margin-top:4px}
.mcb-progress{height:7px;margin:7px 0 5px;border-radius:5px;background:var(--dsw-alias-border-l1);overflow:hidden}
.mcb-progressFill{height:100%;border-radius:5px;background:var(--dsw-alias-brand-primary)}
.mcb-progressFill[data-over]{background:var(--dsw-alias-state-error-primary)}
.mcb-estimateWarn{margin:6px 0 0;color:var(--dsw-alias-state-warn-primary);font-size:11.5px;line-height:1.5}
.mcb-fixRow{display:flex;gap:6px;flex-wrap:wrap;margin-top:7px}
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
.mcb-settingsGrid{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;scrollbar-gutter:stable;display:flex;flex-direction:column;gap:14px;box-sizing:border-box;width:100%;max-width:1180px;margin:0 auto;padding:16px 20px 20px}
.mcb-settingsTop,.mcb-settingsBottom{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(330px,100%),1fr));gap:14px;align-items:start}
.mcb-choiceGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:7px}
.mcb-choice{padding:8px 10px;border:1px solid var(--dsw-alias-border-l1);border-radius:9px;background:var(--dsw-alias-bg-base);color:var(--dsw-alias-label-secondary);font-family:inherit;font-size:12px;text-align:left;cursor:pointer}
.mcb-choice:hover{color:var(--dsw-alias-label-primary)}
.mcb-choice[data-active]{border-color:var(--dsw-alias-brand-primary);background:color-mix(in srgb,var(--dsw-alias-brand-primary) 14%,var(--dsw-alias-bg-base));color:var(--dsw-alias-label-primary);font-weight:600}
.mcb-numRow{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}
.mcb-switchRow{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--dsw-alias-border-l1);font-size:12.5px}
.mcb-switchRow:last-child{border-bottom:0}
.mcb-switch{position:relative;flex:none;width:34px;height:19px;padding:0;border:1px solid var(--dsw-alias-border-l2);border-radius:999px;background:var(--dsw-alias-bg-base);cursor:pointer;transition:background .15s}
.mcb-switch[aria-checked=true]{background:var(--dsw-alias-brand-primary);border-color:var(--dsw-alias-brand-primary)}
.mcb-switch:disabled{opacity:.55;cursor:not-allowed}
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
.mcb-brief{margin:10px 20px 0;padding:11px 13px;border:1px solid var(--dsw-alias-border-l1);border-radius:10px;background:var(--dsw-alias-bg-layer-2);max-height:30%;overflow:auto}
.mcb-dialog{box-sizing:border-box}
.mcb-dialog:has(.mcb-homeShell){width:min(660px,96vw);height:min(552px,92dvh)}
.mcb-dialog:has(.mcb-homeShell .mcb-brief){height:min(760px,92dvh)}
.mcb-shell :is(button,select,input,textarea):focus-visible{outline:2px solid var(--dsw-alias-brand-primary);outline-offset:2px}
.mcb-shell .mcb-tab:focus-visible{outline-offset:-3px}
.mcb-subnav{gap:8px;padding-block:7px;background:var(--dsw-alias-bg-layer-1)}
.mcb-subnav .mcb-tab{font-size:12px;padding:7px 10px;border:0;border-radius:7px}
.mcb-subnav .mcb-tab[data-active]{background:var(--dsw-alias-bg-layer-2);font-weight:600}
.mcb-home{padding:22px 24px 14px;overflow-wrap:anywhere}
.mcb-home h3{margin:0;font-size:17px;font-weight:600;line-height:1.45}
.mcb-homeFields{margin:19px 0 12px;padding:0 16px;background:var(--dsw-alias-bg-layer-1);border:1px solid var(--dsw-alias-border-l1);border-radius:12px}
.mcb-homeField{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,48%);align-items:center;gap:10px;padding:12px 0;font-size:13px;font-weight:500}
.mcb-homeField+.mcb-homeField{border-top:1px solid var(--dsw-alias-border-l1)}
.mcb-homeField .mcb-select,.mcb-homeField .mcb-choice{min-height:37px;font-size:13px}
.mcb-homeField .mcb-helpBtn{width:22px;height:22px}
.mcb-homePair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
.mcb-homePair .mcb-choice{text-align:center;padding:7px 4px}
.mcb-homeLinks{justify-content:space-between;margin-top:8px}
.mcb-homeLinks .mcb-btn{white-space:normal;text-align:left;padding-inline:2px}
.mcb-saveBar{flex-wrap:wrap;overflow:auto;max-height:max(110px,32%);box-sizing:border-box;overflow-wrap:anywhere}
.mcb-saveBar>div:first-child{flex:1 1 170px;min-width:0}
.mcb-saveBar>.mcb-row{margin-left:auto}
.mcb-saveBar .mcb-btn{min-height:36px}
.mcb-toast{overflow-wrap:anywhere;overflow:auto;max-height:16%}
.mcb-btn[data-variant=primary]:hover:not(:disabled){background:var(--dsw-alias-brand-primary);border-color:var(--dsw-alias-label-primary)}
@media (max-width: 860px){
  .mcb-dialog{width:100vw;height:96vh;max-width:100vw;max-height:96vh;border-radius:0}
  .mcb-filterRail{width:164px;padding:12px 10px 16px 12px}
  .mcb-grid{grid-template-columns:repeat(auto-fill,minmax(168px,1fr));padding:12px}
  .mcb-toolbar,.mcb-header,.mcb-tabs{padding-left:12px;padding-right:12px}
  .mcb-subtitle{display:none}
}
@media (max-width: 620px){
  .mcb-dialog,.mcb-dialog:has(.mcb-homeShell),.mcb-dialog:has(.mcb-homeShell .mcb-brief){width:100vw;height:100dvh;max-height:100dvh}
  .mcb-header{padding-block:10px;gap:6px}
  .mcb-brand,.mcb-headerActions{gap:6px}
  .mcb-brandMark{width:32px;height:32px}
  .mcb-title{font-size:14px}
  .mcb-headerActions .mcb-briefLabel{display:none}
  .mcb-tabs{padding-inline:8px;gap:2px}
  .mcb-tab{padding-inline:9px}
  .mcb-tabs:not(.mcb-subnav) .mcb-tab{flex:1;justify-content:center}
  .mcb-subnav{flex-wrap:wrap;justify-content:space-evenly}
  .mcb-subnav .mcb-tab{padding-inline:6px}
  .mcb-home,.mcb-settingsGrid,.mcb-saveBar{padding:12px}
  .mcb-homeFields{padding-inline:12px}
  .mcb-homeField{grid-template-columns:minmax(0,1fr) minmax(0,58%)}
  .mcb-roleRow,.mcb-roleTools{flex-wrap:wrap}
  .mcb-formCard{padding:12px}
  .mcb-numRow{grid-template-columns:repeat(2,minmax(0,1fr))}
  .mcb-toolbar{max-height:22vh;overflow:auto;box-sizing:border-box}
  .mcb-libraryView{flex-direction:column}
  .mcb-filterRail{box-sizing:border-box;max-height:22vh;width:100%;border-right:0;border-bottom:1px solid var(--dsw-alias-border-l1)}
  .mcb-catList{flex-direction:row;flex-wrap:wrap}
  .mcb-catBtn{width:auto}
  .mcb-grid{grid-template-columns:1fr}
  .mcb-headerActions .mcb-chip{display:none}
}
@media (max-width:440px){
  .mcb-homeField{grid-template-columns:minmax(0,1fr);gap:6px}
  .mcb-tab svg{display:none}
  .mcb-homeField .mcb-select,.mcb-homeField .mcb-choice{min-height:40px}
  .mcb-saveBar{gap:6px}
  .mcb-brief,.mcb-toast{margin:6px 10px 0}
}
@media (max-height:560px){
  .mcb-shell{overflow:auto}
  .mcb-body{min-height:260px}
  .mcb-toast,.mcb-brief{flex-shrink:0}
  .mcb-subnav{flex-wrap:nowrap;justify-content:flex-start}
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
        lock: ['M6 11h12v10H6z', 'M9 11V7a3 3 0 0 1 6 0v4'],
        unlock: ['M6 11h12v10H6z', 'M9 11V7a3 3 0 0 1 5.6-1.5'],
        chevron: ['M6 9l6 6 6-6'],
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

    function clampInt(value, low, high, fallback) {
      const n = Number(value)
      if (!Number.isFinite(n)) return fallback
      return Math.min(high, Math.max(low, Math.round(n)))
    }
    function normalizeTeam(team) {
      const source = team && typeof team === 'object' ? team : {}
      const result = {}
      ROLE_KEYS.forEach(key => {
        const n = Number(source[key])
        result[key] = Number.isFinite(n) ? Math.max(0, Math.round(n)) : 0
      })
      return result
    }
    function normalizeRoleModels(models, keys = ROLE_KEYS) {
      const source = models && typeof models === 'object' ? models : {}
      const result = {}
      keys.forEach(key => {
        const entry = source[key]
        if (entry && typeof entry === 'object') {
          const provider = typeof entry.provider === 'string' ? entry.provider : ''
          const model = typeof entry.model === 'string' ? entry.model : ''
          if (provider.trim() || model.trim()) result[key] = { provider: provider.trim(), model: model.trim() }
        }
      })
      return result
    }
    function isSeatNumber(value) {
      return /^[1-9]\d{0,2}$/.test(value) && Number(value) <= 127
    }
    function normalizeSeatModels(models) {
      const result = {}
      for (const role of ROLE_KEYS) {
        const seats = models?.[role]
        if (!seats || typeof seats !== 'object' || Array.isArray(seats)) continue
        const numbers = Object.keys(seats).filter(isSeatNumber)
        const entries = normalizeRoleModels(seats, numbers)
        if (Object.keys(entries).length) result[role] = entries
      }
      return result
    }
    function roleModelKey(entry) {
      if (!entry || !entry.provider || !entry.model) return ''
      return JSON.stringify([entry.provider, entry.model])
    }
    function normalizeManagement(raw) {
      const src = raw && typeof raw === 'object' ? raw : {}
      const pickKeys = (value, allowed) => Array.isArray(value)
        ? Array.from(new Set(value.filter(key => allowed.includes(key)))) : []
      const bool = key => src[key] === undefined ? DEFAULT_MANAGEMENT[key] : !!src[key]
      const collaboration = {}
      const rawCollab = src.collaboration && typeof src.collaboration === 'object' ? src.collaboration : {}
      COLLAB_KEYS.forEach(key => {
        if (COLLAB_MODES.includes(rawCollab[key])) collaboration[key] = rawCollab[key]
      })
      const mode = MANAGE_MODES.includes(src.mode) ? src.mode : DEFAULT_MANAGEMENT.mode
      const fusionMode = FUSION_MODES.includes(src.fusionMode) ? src.fusionMode : DEFAULT_MANAGEMENT.fusionMode
      const result = {
        mode,
        countLocks: pickKeys(src.countLocks, ROLE_KEYS),
        modelLocks: pickKeys(src.modelLocks, ROLE_KEYS),
        autoModels: bool('autoModels'),
        dynamic: bool('dynamic'),
        addRoles: bool('addRoles'),
        askBudget: bool('askBudget'),
        showPlan: mode === 'assisted' ? true : bool('showPlan'),
        fusionMode,
        fusionScopes: src.fusionScopes === undefined
          ? DEFAULT_MANAGEMENT.fusionScopes.slice()
          : pickKeys(src.fusionScopes, FUSION_SCOPES),
        reusePanel: bool('reusePanel'),
        keepDecisions: bool('keepDecisions'),
        askConflict: bool('askConflict'),
        collaboration,
      }
      if (fusionMode === 'auto' && Array.isArray(src.fusionPhases)) {
        result.fusionPhases = pickKeys(src.fusionPhases, ['prepare', 'design', 'build', 'review'])
      }
      return result
    }
    function localFusionPreview(team, mgmt) {
      const reviewRoles = STAGES.find(stage => stage.id === 'review').roles
      const hasOutput = key => key === 'review'
        ? reviewRoles.some(role => team[role] > 0)
        : (team[key] > 0)
      const phases = new Set()
      const allowed = Array.isArray(mgmt.fusionPhases) ? mgmt.fusionPhases : ['prepare', 'design', 'build', 'review']
      mgmt.fusionScopes.forEach(key => {
        const phase = SCOPE_PHASE[key]
        if (!allowed.includes(phase) || !hasOutput(key)) return
        if (phase === 'design' && team.designers < 2) return
        phases.add(phase)
      })
      const extraSeats = !mgmt.reusePanel && team.integrators > 0
        ? Math.max(0, phases.size - 1) * team.integrators : 0
      return { extraSeats, phases: Array.from(phases) }
    }
    function stageSizes(team) {
      const sizes = {}
      STAGES.forEach(stage => {
        sizes[stage.id] = stage.roles.reduce((sum, key) => sum + (team[key] || 0), 0)
      })
      return sizes
    }
    function formatNumber(value) {
      return Number(value || 0).toLocaleString('en-US')
    }

    function HelpTip({ text, label }) {
      const [hover, setHover] = useState(false)
      const [pinned, setPinned] = useState(false)
      const [pos, setPos] = useState(null)
      const btnRef = useRef(null)
      const delay = useRef(null)
      const tipId = useRef('mcb-tip-' + Math.random().toString(36).slice(2, 9)).current
      const visible = hover || pinned
      const place = useCallback(() => {
        const rect = btnRef.current && btnRef.current.getBoundingClientRect()
        if (!rect) return null
        const width = Math.min(400, Math.max(250, window.innerWidth - 32))
        const left = Math.max(16, Math.min(rect.left, window.innerWidth - width - 16))
        const top = rect.bottom + 8 + 240 > window.innerHeight
          ? Math.max(16, rect.top - 248)
          : rect.bottom + 8
        return { left, top, width }
      }, [])
      const showHover = useCallback(() => { clearTimeout(delay.current); setHover(true) }, [])
      const hideAll = useCallback(() => { clearTimeout(delay.current); setHover(false); setPinned(false) }, [])
      useEffect(() => () => clearTimeout(delay.current), [])
      useEffect(() => {
        if (!visible) return
        const onKey = event => {
          if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); hideAll() }
        }
        const outside = event => { if (!btnRef.current?.parentElement?.contains(event.target)) hideAll() }
        const onScroll = () => {
          const r = btnRef.current?.getBoundingClientRect()
          if (!r || r.bottom < 0 || r.top > window.innerHeight) hideAll()
          else setPos(place())
        }
        window.addEventListener('pointerdown', outside, true)
        window.addEventListener('keydown', onKey, true)
        window.addEventListener('resize', onScroll)
        window.addEventListener('scroll', onScroll, true)
        return () => {
          window.removeEventListener('pointerdown', outside, true)
          window.removeEventListener('keydown', onKey, true)
          window.removeEventListener('resize', onScroll)
          window.removeEventListener('scroll', onScroll, true)
        }
      }, [visible, hideAll, place])
      return h('span', {
        className: 'mcb-helpWrap',
        onMouseEnter: () => { setPos(place()); showHover() },
        onMouseLeave: () => { delay.current = setTimeout(() => setHover(false), 160) },
      },
        h('button', {
          ref: btnRef,
          type: 'button',
          className: 'mcb-helpBtn',
          'data-open': visible || undefined,
          'aria-label': label || '?',
          'aria-expanded': visible,
          'aria-describedby': visible ? tipId : undefined,
          'aria-pressed': pinned,
          onFocus: () => { setPos(place()); showHover() },
          onBlur: hideAll,
          onClick: () => { if (pinned) hideAll(); else { setPos(place()); setPinned(true) } },
          onKeyDown: event => { if (event.key === 'Escape') { hideAll(); event.stopPropagation() } },
        }, '?'),
        visible && h('span', {
          id: tipId, role: 'tooltip', className: 'mcb-helpPop',
          style: pos || { left: 16, top: 16, width: 300 },
        }, text),
      )
    }

      function CollapseButton({ open, label, toggle, children }) {
        return h('button', {
          type: 'button', className: 'mcb-collapseBtn',
          'aria-expanded': !!open, 'aria-label': label, title: label, onClick: toggle,
        }, icon('chevron', 13), children || null)
      }

      function ToggleRow({ label, tip, checked, onToggle, disabled }) {
        return h('div', { className: 'mcb-switchRow' },
          h('div', null, h('strong', null, label, tip ? h(HelpTip, { text: tip, label }) : null)),
          h('button', {
            type: 'button', role: 'switch', className: 'mcb-switch',
            'aria-checked': !!checked, 'aria-label': label, disabled: !!disabled, onClick: onToggle,
          }))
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
          const raw = input && typeof input === 'object' ? input : {}
          const roleModels = normalizeRoleModels(raw.roleModels)
          const management = normalizeManagement(raw.management)
          let modelPolicy = MODEL_POLICIES.includes(raw.modelPolicy) ? raw.modelPolicy : DEFAULT_SETTINGS.modelPolicy
          if (raw.modelPolicy === undefined && ['custom', 'smart'].includes(raw.mode)) {
            if (Object.keys(roleModels).length || management.modelLocks.length) modelPolicy = 'manual'
            else if ((raw.mode === 'smart' || management.mode !== 'manual') && management.autoModels) modelPolicy = 'auto'
          }
          return Object.assign({}, DEFAULT_SETTINGS, raw, {
            selected: Array.isArray(raw.selected) ? raw.selected.slice() : [],
            modelPolicy,
            parallelMode: PARALLEL_MODES.includes(raw.parallelMode) ? raw.parallelMode : DEFAULT_SETTINGS.parallelMode,
            draftQuality: DRAFT_QUALITIES.includes(raw.draftQuality) ? raw.draftQuality : DEFAULT_SETTINGS.draftQuality,
            scheduling: SCHEDULES.includes(raw.scheduling) ? raw.scheduling : DEFAULT_SETTINGS.scheduling,
            maxAgents: clampInt(raw.maxAgents, 1, 128, DEFAULT_SETTINGS.maxAgents),
            projectLimit: clampInt(raw.projectLimit, 1, 128, DEFAULT_SETTINGS.projectLimit),
            tokenBudget: clampInt(raw.tokenBudget, 0, 100000000, DEFAULT_SETTINGS.tokenBudget),
            variants: clampInt(raw.variants, 1, 4, DEFAULT_SETTINGS.variants),
            retries: clampInt(raw.retries, 0, 3, DEFAULT_SETTINGS.retries),
            autoBatch: raw.autoBatch === undefined ? DEFAULT_SETTINGS.autoBatch : !!raw.autoBatch,
            customTeam: raw.customTeam && typeof raw.customTeam === 'object' && Object.keys(raw.customTeam).length
              ? normalizeTeam(raw.customTeam) : {},
            roleModels, management, seatModels: normalizeSeatModels(raw.seatModels),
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
          const [tab, setTab] = useState('home')
          const editing = tab === 'home' || tab === 'settings'
          const advancedRef = useRef(null)
          const [jump, setJump] = useState('')
          function showSettings(section = 'mode') {
            setTab('settings')
            setJump(section)
          }
          useEffect(() => {
            if (!jump || tab !== 'settings' || !advancedRef.current) return
            const target = advancedRef.current.querySelector(`[data-section="${jump}"]`)
            target?.focus({ preventScroll: true })
            target?.scrollIntoView({ block: 'start' })
            setJump('')
          }, [jump, tab])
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
          const draftRevision = useRef(0)
          const [saveError, setSaveError] = useState('')
          const [detail, setDetail] = useState(null)
          const [busy, setBusy] = useState('')
          const [toast, setToast] = useState(null)
          const [confirm, setConfirm] = useState(null)
          function closeWorkshop() {
            if (detail) { setDetail(null); return }
            const dirty = settingsDirtyRef.current
            if (!dirty && !brief.trim()) { close(); return }
            confirmAction({title:labelOf(t,dirty ? 'settings.discard' : 'brief.discardTitle'),
              message:[dirty && labelOf(t,'settings.discardHint'), brief.trim() && labelOf(t,'brief.discard')].filter(Boolean).join(' '),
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
          const [modelsInfo, setModelsInfo] = useState(null)
          const modelsSeq = useRef(0)
          const [presetName, setPresetName] = useState('')
          const [selectedPreset, setSelectedPreset] = useState('')
          const [modelRole, setModelRole] = useState('designers')
          const [modelSeat, setModelSeat] = useState(null)
          const [openGroups, setOpenGroups] = useState({
            manageMore: false, fusionScopes: false, fusionCollab: false,
          })
          const [openStages, setOpenStages] = useState({
            prepare: true, design: true, integrate: true, build: true, review: true,
          })
          const [targetLibrary, setTargetLibrary] = useState('meridian')
          const [brief, setBrief] = useState('')
          const [showBrief, setShowBrief] = useState(false)
          const [paths, setPaths] = useState({
            import: '', collect: '', export: '', repoUrl: null,
          })
          const toastTimer = useRef(null)

          const notify = useCallback((text, tone, savedDraft = false) => {
            setToast({ text, tone: tone || 'success', savedDraft })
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
                setSettingsDraft(prev => ({ ...prev, selected: (result && result.settings && result.settings.selected) || [] }))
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
          const smart = settings.mode === 'smart'
          const fixed = FIXED_TEAMS.includes(settings.mode)
          const multiplayer = settings.mode !== 'energy'
          const automaticModels = !['default', 'manual'].includes(settings.modelPolicy)
          const allocation = settings.customTeam || {}
          const automatic = !Object.keys(allocation).length
          const teamInput = JSON.stringify(teamPresetPayload(settings))
          // Reuse the same preview across Basics and Advanced, never across different drafts.
          const matchingEstimate = estimate?.input === teamInput ? estimate : null
          const currentEstimate = matchingEstimate?.rows
          const estimateError = matchingEstimate?.error
          const activePreview = currentEstimate?.find(row => row.mode === settings.mode)
          const autoTeam = custom && activePreview?.team
          const awaitingTeam = custom && automatic && !autoTeam
          const assigned = automatic ? normalizeTeam(autoTeam) : normalizeTeam(allocation)
          const sizes = stageSizes(assigned)
          const mgmt = settings.management
          const fusionPreview = localFusionPreview(assigned, mgmt)
          const used = 1 + ROLE_KEYS.reduce((sum, key) => sum + (assigned[key] || 0), 0) + fusionPreview.extraSeats
          const checkedTeam = !custom || awaitingTeam ? null : assigned
          const checkedUsed = used
          const checkedSizes = checkedTeam ? stageSizes(checkedTeam) : sizes
          // Presets count subagents, while the legacy custom limit includes the lead.
          // Only the host can determine live capacity (including the host preset).
          const customParallel = settings.parallelMode === 'custom'
          const requestedSeats = customParallel ? settings.maxAgents - 1 : PARALLEL_SEATS[settings.parallelMode]
          const checkedOverflow = checkedTeam && requestedSeats !== undefined &&
            STAGES.some(stage => checkedSizes[stage.id] > requestedSeats)
          const missingScope = checkedTeam?.integrators && STAGES.find(s => s.id === 'build').roles.find(key =>
            checkedTeam[key] > 1 && mgmt.collaboration[key] === 'compete' &&
            (!mgmt.fusionScopes.includes(key) || !fusionPreview.phases.includes('build')))
          const teamError = !checkedTeam ? '' : checkedUsed > settings.projectLimit
            ? formatVars(labelOf(t, 'team.excess'), { used: checkedUsed, limit: settings.projectLimit })
            : checkedUsed > 1 && requestedSeats === 0 ? labelOf(t, 'team.needSeats')
              : checkedUsed > 1 && !checkedTeam.designers ? labelOf(t, 'team.needDraft')
                : missingScope ? formatVars(labelOf(t, 'team.needScope'), { role: labelOf(t, `team.${missingScope}`) })
                : checkedTeam.integrators && !fusionPreview.phases.length ? labelOf(t, 'team.needTwo')
                  : !settings.autoBatch && checkedOverflow ? labelOf(t, 'team.needBatch') : ''
          const teamFix = !checkedTeam ? null : checkedUsed > settings.projectLimit && checkedUsed <= 128
            ? { label: formatVars(labelOf(t, 'team.fixLimit'), { used: checkedUsed }), patch: { projectLimit: checkedUsed } }
            : checkedUsed > 1 && requestedSeats === 0
              ? { label: labelOf(t, 'team.fixSeats'), patch: { maxAgents: 2 } }
              : !settings.autoBatch && checkedOverflow
                ? { label: labelOf(t, 'team.fixBatch'), patch: { autoBatch: true } }
                : null
          const teamText = team => {
            const norm = normalizeTeam(team)
            const subs = Object.values(norm).reduce((a, b) => a + b, 0)
            return formatVars(labelOf(t, 'team.counts'), {
              used: 1 + subs + localFusionPreview(norm,mgmt).extraSeats,
              p: norm.planners + norm.researchers,
              d: norm.designers,
              i: norm.integrators,
              b: norm.builders + norm.roofers + norm.interiors + norm.landscape + norm.decorators,
              r: norm.structural + norm.artistic + norm.access + norm.reviewers,
            })
          }
          function teamPresetPayload(src) {
            const result = {}
            PRESET_KEYS.forEach(key => { if (src[key] !== undefined) result[key] = src[key] })
            return result
          }
          const savedRepo = data?.settings?.github ?? DEFAULT_SETTINGS.github
          const repoUrl = (paths.repoUrl ?? savedRepo).trim()
          // The brief is available even in Library. Its automatic team must not depend on the visible tab.
          const needsEstimate = !!data && (custom || tab === 'settings' || (tab === 'home' && (fixed || smart))) && !teamError && !matchingEstimate
          useEffect(() => {
            if (!needsEstimate) return
            let active = true
            const timer = setTimeout(async () => {
              try {
                const rows = await call('estimate', { settings: JSON.parse(teamInput) })
                if (!Array.isArray(rows) || (settings.mode !== 'ask' && !rows.some(row => row.mode === settings.mode))) {
                  throw new Error(labelOf(t, 'team.unavailable'))
                }
                if (custom && automatic) {
                  const team = rows?.find(row => row.mode === 'custom')?.team
                  if (!team || !ROLE_KEYS.every(key => Number.isInteger(team[key]) && team[key] >= 0)) {
                    throw new Error(labelOf(t, 'team.unavailable'))
                  }
                }
                if (active) setEstimate({ input: teamInput, rows })
              } catch (error) {
                if (active) setEstimate({ input: teamInput, error: error.message || String(error) })
              }
            }, 180)
            return () => { active = false; clearTimeout(timer) }
          }, [needsEstimate, teamInput, custom, automatic, settings.mode])
          function retryEstimate() {
            setEstimate(null)
          }
          function teamStatus() {
            return h('div', { role: 'status', className: 'mcb-row mcb-hint' },
              labelOf(t, estimateError ? 'team.unavailable' : 'team.pending'),
              estimateError && h('button', { type: 'button', className: 'mcb-btn mcb-sm', onClick: retryEstimate },
                labelOf(t, 'team.retry')))
          }
          function fixedEstimate(row, detailed = false) {
            if (row.policyError) return row.policyError
            if (!row.team || !Number.isInteger(row.headcount) || !Number.isInteger(row.construction)) {
              return labelOf(t, 'team.unavailable')
            }
            const reduced = row.downgraded?.length || row.headcount < row.target
            return [
              formatVars(labelOf(t, 'estimate.fixed'), { people: row.headcount, construction: row.construction }),
              detailed && Number.isInteger(row.peak) && formatVars(labelOf(t, 'estimate.peak'), { count: row.peak }),
              detailed && Number.isInteger(row.batchCount) && formatVars(labelOf(t, 'estimate.batches'), { count: row.batchCount }),
              Number.isFinite(row.tokenEstimate) && formatVars(labelOf(t, 'estimate.tokens'), { count: formatNumber(row.tokenEstimate) }),
              reduced && (!isEnglish() && row.downgraded?.length ? row.downgraded.join('；') :
                formatVars(labelOf(t, 'estimate.reduced'), { target: row.target })),
              detailed && reduced && formatVars(labelOf(t,'estimate.limits'), {people:settings.projectLimit,
                cap:customParallel ? settings.maxAgents : labelOf(t, `parallelMode.${settings.parallelMode}`),
                tokens:settings.tokenBudget ? formatNumber(settings.tokenBudget) : labelOf(t,'home.noLimit')}),
            ].filter(Boolean).join(' · ')
          }
          const loadModels = useCallback(async () => {
            const seq = ++modelsSeq.current
            setModelsInfo(null)
            try {
              const result = await call('models', {})
              if (seq !== modelsSeq.current) return
              setModelsInfo({
                models: result?.available && Array.isArray(result.models) ? result.models.filter(roleModelKey) : [],
                error: '',
              })
            } catch (error) {
              if (seq === modelsSeq.current) setModelsInfo({ models: [], error: error?.message || String(error) })
            }
          }, [])
          const needModels = !!data && multiplayer && (tab === 'settings' || (tab === 'home' && settings.modelPolicy !== 'default'))
          useEffect(() => {
            if (needModels) void loadModels()
            return () => { ++modelsSeq.current }
          }, [needModels, loadModels])
          const presets = Array.isArray(data?.presets) ? data.presets : []
          const preset = presets.find(entry => entry.name === selectedPreset) || null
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
          const help = (key, strong = false, vars) => h('p', {
            className: strong ? 'mcb-note' : 'mcb-hint',
          }, formatVars(labelOf(t, key), vars))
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
            ++draftRevision.current
            setToast(prev => prev?.savedDraft ? null : prev)
            setSaveError('')
            settingsDirtyRef.current = true
            setSettingsDirty(true)
            setSettingsDraft(prev => Object.assign({}, normalizeSettings(prev || (data && data.settings)), partial))
          }
          function chooseMode(mode) {
            if (mode === settings.mode) return
            // Smart changes only the project mode; the saved custom policy stays intact.
            if ((custom || smart) && FIXED_TEAMS.includes(mode)) {
              confirmAction({
                title: formatVars(labelOf(t, 'home.review'), { mode: labelOf(t, `mode.${mode}`) }),
                message: labelOf(t, 'home.leave'),
                run: () => patchSettings({ mode }),
              })
            } else patchSettings({ mode })
          }
          function choosePolicy(modelPolicy) {
            if (mgmt.autoModels || ['default', 'manual'].includes(modelPolicy)) {
              patchSettings({ modelPolicy })
            } else {
              confirmAction({
                title: labelOf(t, 'mgmt.autoModels'), message: labelOf(t, 'models.confirm'),
                run: () => patchSettings({ modelPolicy, management: { ...mgmt, autoModels: true } }),
              })
            }
          }
          function patchManagement(partial) {
            const current = settingsDraft?.management || normalizeSettings(data && data.settings).management
            patchSettings({ management: normalizeManagement(Object.assign({}, current, partial)) })
          }
          function toggleGroup(key) {
            setOpenGroups(prev => Object.assign({}, prev, { [key]: !prev[key] }))
          }
          function toggleStage(id) {
            setOpenStages(prev => Object.assign({}, prev, { [id]: !prev[id] }))
          }
          function toggleCountLock(key) {
            if (awaitingTeam) return
            const mg = settings.management
            const locked = mg.countLocks.includes(key)
            const countLocks = locked ? mg.countLocks.filter(entry => entry !== key) : mg.countLocks.concat(key)
            const nextTeam = locked ? settings.customTeam
              : Object.assign({}, normalizeTeam(Object.keys(settings.customTeam).length ? settings.customTeam : assigned))
            patchSettings({
              customTeam: nextTeam,
              management: normalizeManagement(Object.assign({}, mg, { countLocks })),
            })
          }
          function toggleModelLock(key) {
            if (awaitingTeam) return
            const mg = settings.management
            const locked = mg.modelLocks.includes(key)
            const modelLocks = locked ? mg.modelLocks.filter(entry => entry !== key) : mg.modelLocks.concat(key)
            patchManagement({ modelLocks })
          }
          function applySuggestedTeam(size) {
            if (awaitingTeam) return
            const suggested = RECOMMENDED_TEAMS[size]
            if (!suggested) return
            const base = Object.assign({}, normalizeTeam(assigned), normalizeTeam(suggested))
            settings.management.countLocks.forEach(key => { base[key] = assigned[key] || 0 })
            patchSettings({ customTeam: base })
          }
          function toggleFusionScope(key) {
            const scopes = settings.management.fusionScopes
            const next = scopes.includes(key) ? scopes.filter(entry => entry !== key) : scopes.concat(key)
            patchManagement({ fusionScopes: next })
          }
          function setCollaboration(key, value) {
            const next = Object.assign({}, settings.management.collaboration)
            if (COLLAB_MODES.includes(value)) next[key] = value
            else delete next[key]
            patchManagement({ collaboration: next })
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
              if (options?.success) {
                const message = options.success(result)
                if (message) notify(message, 'success', options.savedDraft)
              } else if (result && result.message) notify(result.message, 'success')
              else notify(formatVars(labelOf(t, 'toast.done'), { action: name }), 'success')
              if (options && options.after) await options.after(result)
              if (detail) setDetail(null)
              await refresh()
            } catch (error) {
              const message = error && error.message ? error.message : String(error)
              if (options?.onError) options.onError(message)
              else notify(formatVars(labelOf(t, 'toast.error'), { message }), 'error')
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
            if (!data || busy || loading || !settingsDirty || validationError || fixedPending) return
            const revision = draftRevision.current
            setSaveError('')
            void execute(labelOf(t, 'settings.save'), () => call('settings', { settings }), {
              savedDraft: true,
              success: () => revision === draftRevision.current ? labelOf(t, 'home.saved') : null,
              onError: message => { if (revision === draftRevision.current) setSaveError(message) },
              after: () => {
                if (revision !== draftRevision.current) return
                settingsDirtyRef.current = false
                setSettingsDirty(false)
              },
            })
          }
          function doSavePreset() {
            const name = presetName.trim()
            if (!name || teamError || fixedError || fixedPending) return
            const payload = teamPresetPayload(settings)
            const done = () => { setPresetName(''); setSelectedPreset(name) }
            const run = overwrite => void execute(labelOf(t, 'settings.presetSave'),
              () => call('savePreset', { name, settings: payload, overwrite }), { after: done })
            if (presets.some(entry => entry.name === name)) {
              confirmAction({
                title: labelOf(t, 'settings.presetOverwriteTitle'),
                message: formatVars(labelOf(t, 'settings.presetOverwriteMessage'), { name }),
                danger: false,
                button: labelOf(t, 'settings.presetSave'),
                run: () => run(true),
              })
            } else run(false)
          }
          function doLoadPreset(name) {
            const entry = presets.find(item => item.name === name)
            if (!entry) { notify(labelOf(t, 'settings.presetChoose'), 'error'); return }
            confirmAction({
              title: labelOf(t, 'settings.presetLoad'),
              message: formatVars(labelOf(t, 'home.replace'), { name }),
              button: labelOf(t, 'settings.presetLoad'),
              run: () => {
                patchSettings(teamPresetPayload(normalizeSettings(entry.settings)))
                setSelectedPreset(name)
                notify(formatVars(labelOf(t, 'settings.presetLoaded'), { name }), 'success')
              },
            })
          }
          function doDeletePreset(name) {
            if (!name) { notify(labelOf(t, 'settings.presetChoose'), 'error'); return }
            confirmAction({
              title: labelOf(t, 'settings.presetDeleteTitle'),
              message: formatVars(labelOf(t, 'settings.presetDeleteMessage'), { name }),
              danger: true,
              button: labelOf(t, 'settings.presetDelete'),
              run: () => void execute(labelOf(t, 'settings.presetDelete'),
                () => call('deletePreset', { name }),
                { after: () => { if (selectedPreset === name) setSelectedPreset('') } }),
            })
          }
          const availableModels = modelsInfo?.models || []
          const catalog = new Map(availableModels.map(item => [roleModelKey(item), item]))
          const bySeat = modelSeat !== null
          const validSeat = !bySeat || isSeatNumber(modelSeat)
          const roleLocked = mgmt.modelLocks.includes(modelRole)
          const currentModel = bySeat ? settings.seatModels[modelRole]?.[modelSeat] : settings.roleModels[modelRole]
          const assignments = []
          if (needModels) for (const role of ROLE_KEYS) {
            if (settings.roleModels[role]) assignments.push({ role, seat: null, entry: settings.roleModels[role] })
            for (const [seat, entry] of Object.entries(settings.seatModels[role] || {})) assignments.push({ role, seat, entry })
          }
          const missingModel = entry => !!modelsInfo && !modelsInfo.error && !catalog.has(roleModelKey(entry))
          const missingCount = assignments.filter(item => missingModel(item.entry)).length
          function patchModel(value) {
            if (!validSeat || (!bySeat && roleLocked)) return
            const entry = catalog.get(value)
            if (value && !entry) return
            const next = { ...(bySeat ? settings.seatModels[modelRole] : settings.roleModels) }
            const key = bySeat ? modelSeat : modelRole
            if (entry) next[key] = { provider: entry.provider, model: entry.model }
            else delete next[key]
            if (!bySeat) return patchSettings({ roleModels: next })
            const seatModels = { ...settings.seatModels }
            if (Object.keys(next).length) seatModels[modelRole] = next
            else delete seatModels[modelRole]
            patchSettings({ seatModels })
          }
          function doCopyBrief() {
            if (awaitingTeam) return
            if (teamError) { notify(teamError,'error'); return }
            const chosen = Array.from(selectedKeys).sort()
            const lines = [
              (brief || '').trim(),
              `${labelOf(t, 'brief.mode')}: ${labelOf(t, `mode.${settings.mode}`)}`,
              `${labelOf(t, 'brief.reuse')}: ${labelOf(t, `reuse.${settings.reuse}`)}`,
              custom ? teamText(assigned) : smart ? labelOf(t, 'help.smart') : null,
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
            { id: 'home', label: labelOf(t, 'tab.home'), icon: 'blueprint' },
            { id: 'settings', label: labelOf(t, 'tab.settings'), icon: 'gear' },
            { id: 'library', label: labelOf(t, 'tab.library'), icon: 'folder' },
          ]
          const libraryTabs = [
            { id: 'library', label: labelOf(t, 'tab.browse'), icon: 'search' },
            { id: 'libraries', label: labelOf(t, 'tab.libraries'), icon: 'folder' },
            { id: 'sync', label: labelOf(t, 'tab.sync'), icon: 'sync' },
            { id: 'trash', label: `${labelOf(t, 'trash.tab')} (${trash.length})`, icon: 'trash' },
          ]
          function navigation(entries, nested = false) {
            const current = nested || editing ? tab : 'library'
            return h('nav', {
              className: nested ? 'mcb-tabs mcb-subnav' : 'mcb-tabs',
              'aria-label': labelOf(t, nested ? 'tab.library' : 'app.title'),
            }, ...entries.map(entry => h('button', {
              key: entry.id, type: 'button', className: 'mcb-tab',
              'aria-current': current === entry.id ? 'page' : undefined,
              'data-active': current === entry.id || undefined,
              onClick: () => { if (current !== entry.id) setTab(entry.id) },
            }, icon(entry.icon, 14), entry.label)))
          }
          const invalidRepo = settings.github && !validUrl(settings.github)
          const fixedError = fixed && (estimateError || activePreview?.policyError)
          const fixedPending = fixed && !activePreview && !estimateError
          const validationError = teamError || fixedError || (invalidRepo ? labelOf(t, 'sync.invalidUrl') : '')
          const issue = validationError || saveError || loadError
          const activeModeHelp = `help.${settings.mode}`
          const estimateWarning = (custom || fixed || smart) && (estimateError || activePreview?.policyError ||
            (activePreview?.budgetExceeded && labelOf(t, 'home.over')))
          function quickField(key, options) {
            const title = labelOf(t, `home.${key}`)
            const selected = settings[key]
            const isPair = key === 'selection'
            const caption = value => labelOf(t, isPair || value === 'original'
              ? `home.${value}` : `${key}.${value}`)
            const tip = labelOf(t, key === 'mode' ? activeModeHelp : key === 'modelPolicy' ? `policyHelp.${selected}` : `help.${selected}`)
            return h('div', { className: 'mcb-homeField' },
              h('div', null,
                isPair ? h('span', { id: 'mcb-selection' }, title) : h('label', { htmlFor: `mcb-quick-${key}` }, title),
                h(HelpTip, { text: tip, label: title })),
              isPair ? h('div', { className: 'mcb-homePair', role: 'group', 'aria-labelledby': 'mcb-selection' },
                ...options.map(value => h('button', {
                  key: value, type: 'button', className: 'mcb-choice',
                  'data-active': selected === value || undefined, 'aria-pressed': selected === value,
                  onClick: () => { if (selected !== value) patchSettings({ selection: value }) },
                }, caption(value)))) : h('select', {
                  className: 'mcb-select', id: `mcb-quick-${key}`, value: selected,
                  onChange: e => key === 'mode' ? chooseMode(e.target.value) : key === 'modelPolicy'
                    ? choosePolicy(e.target.value) : patchSettings({ [key]: e.target.value }),
                }, ...options.map(value => h('option', { key: value, value }, caption(value)))),
            )
          }
          function policyField(key, values) {
            const title = labelOf(t, `settings.${key}`)
            return h('div', { key },
              h('span', { className: 'mcb-label' },
                h('label', { htmlFor: `mcb-${key}` }, title),
                h(HelpTip, { text: labelOf(t, `help.${key}`), label: title })),
              h('select', { id: `mcb-${key}`, className: 'mcb-select', value: settings[key],
                onChange: e => patchSettings({ [key]: e.target.value }) },
              ...values.map(value => h('option', { key: value, value }, labelOf(t, `${key}.${value}`)))))
          }
          function modelNotice() {
            if (!modelsInfo) return null
            if (modelsInfo.error) return help('settings.modelError', true, { message: modelsInfo.error })
            if (!catalog.size) return help('settings.modelUnavailable', true)
            if (missingCount) return help('models.invalid', true, { count: missingCount })
            return null
          }
          function modelEditor() {
            const policy = settings.modelPolicy
            const seats = fixed ? activePreview?.team?.[modelRole] :
              custom && mgmt.mode === 'manual' && !awaitingTeam ? assigned[modelRole] : undefined
            const currentKey = roleModelKey(currentModel)
            const locked = !bySeat && roleLocked
            const inspectLabel = formatVars(labelOf(t, 'models.inspect'), { count: assignments.length })
            return h('section', { className: 'mcb-formCard', 'data-section': 'models', tabIndex: -1 },
              h('div', { className: 'mcb-row', style: { justifyContent: 'space-between' } },
                h('h3', null, labelOf(t, 'home.modelPolicy')),
                h('button', { type: 'button', className: 'mcb-btn mcb-sm', disabled: !modelsInfo,
                  onClick: () => void loadModels() }, icon('refresh', 12), labelOf(t, 'settings.modelRefresh'))),
              h('div', { className: 'mcb-modelFields' },
                h('select', { className: 'mcb-select', value: policy, 'aria-label': labelOf(t, 'home.modelPolicy'),
                  onChange: e => choosePolicy(e.target.value) },
                ...MODEL_POLICIES.map(value => h('option', { key: value, value }, labelOf(t, `modelPolicy.${value}`)))),
                assignments.length > 0 && h('label', { className: 'mcb-label' }, inspectLabel,
                  h('select', { className: 'mcb-select', value: '', 'aria-label': inspectLabel,
                    onChange: e => {
                      const item = assignments[e.target.value]
                      if (item) { setModelRole(item.role); setModelSeat(item.seat) }
                    } },
                  h('option', { value: '', disabled: true }, labelOf(t, 'models.check')),
                  ...assignments.map(({ role, seat, entry }, index) => h('option', { key: `${role}-${seat}`, value: index },
                    `${missingModel(entry) ? labelOf(t, 'models.mark') + ' · ' : ''}${labelOf(t, `team.${role}`)} ${seat ? '#' + seat : labelOf(t, 'models.all')} · ${entry.provider} / ${entry.model}`))))),
              help(`policyHelp.${policy}`, policy === 'default'),
              automaticModels && h(ToggleRow, { label: labelOf(t, 'mgmt.autoModels'), tip: labelOf(t, 'mgmt.help.autoModels'),
                checked: mgmt.autoModels, onToggle: () => patchManagement({ autoModels: !mgmt.autoModels }) }),
              h('div', { className: 'mcb-modelFields' },
                h('label', { className: 'mcb-label' }, labelOf(t, 'models.role'),
                  h('select', { className: 'mcb-select', value: modelRole,
                    onChange: e => { setModelRole(e.target.value); setModelSeat(null) } },
                  ...ROLE_KEYS.map(role => h('option', { key: role, value: role }, labelOf(t, `team.${role}`),
                    mgmt.modelLocks.includes(role) ? ' · ' + labelOf(t, settings.roleModels[role] ? 'mgmt.modelLockedCustom' : 'mgmt.modelLockedFollow') : '')))),
                h('div', { className: 'mcb-row' },
                  ...[false, true].map(single => h('button', { key: String(single), type: 'button', className: 'mcb-btn mcb-sm',
                    'data-active': bySeat === single || undefined, 'aria-pressed': bySeat === single,
                    onClick: () => { if (bySeat !== single) setModelSeat(single ? '1' : null) } },
                  labelOf(t, single ? 'models.one' : 'models.all')))),
                bySeat && h('label', { className: 'mcb-label' }, labelOf(t, 'models.number'),
                  h('input', { className: 'mcb-input', type: 'number', min: 1, max: 127, value: modelSeat,
                    'aria-invalid': !validSeat, onChange: e => setModelSeat(e.target.value) })),
                h('label', { className: 'mcb-label' }, labelOf(t, 'settings.modelToggle'),
                  h('select', { className: 'mcb-select', value: catalog.has(currentKey) ? currentKey : '',
                    disabled: locked || !validSeat || !catalog.size, onChange: e => patchModel(e.target.value) },
                  h('option', { value: '' }, labelOf(t, !modelsInfo ? 'common.loading' : 'models.inherit')),
                  ...Array.from(catalog, ([value, item]) => h('option', { key: value, value }, `${item.provider} / ${item.label || item.model}`))))),
              h('div', { className: 'mcb-row' },
                !bySeat && h('button', { type: 'button', className: 'mcb-btn mcb-sm', disabled: awaitingTeam,
                  'aria-pressed': roleLocked, title: labelOf(t, roleLocked ? 'mgmt.modelLockHint' : 'mgmt.modelUnlockHint'),
                  onClick: () => toggleModelLock(modelRole) }, icon(roleLocked ? 'lock' : 'unlock', 12),
                labelOf(t, roleLocked ? 'mgmt.modelUnlock' : 'mgmt.modelLock')),
                h('button', { type: 'button', className: 'mcb-btn mcb-sm', disabled: locked || !currentModel || !validSeat,
                  onClick: () => patchModel('') }, labelOf(t, 'settings.modelClear')),
                currentModel && h('span', { className: missingModel(currentModel) ? 'mcb-assignmentError' : 'mcb-hint', style: { overflowWrap: 'anywhere' } },
                  missingModel(currentModel) && labelOf(t, 'settings.modelExpired'), currentModel.provider, ' / ', currentModel.model)),
              h('p', { className: 'mcb-hint', role: 'status' }, Number.isInteger(seats)
                ? formatVars(labelOf(t,'models.current'),{count:seats})
                : labelOf(t,'models.undecided'),
                bySeat && validSeat && Number(modelSeat)>seats && ' '+formatVars(labelOf(t,'models.idle'),{seat:modelSeat})),
              help('models.override'), policy !== 'default' && (modelNotice() || (modelsInfo && help('settings.modelAvailable'))))
          }

          return h('div', { className: `mcb-shell${tab === 'home' ? ' mcb-homeShell' : ''}`, 'data-mc-studio': true },
            h('header', { className: 'mcb-header' },
              h('div', { className: 'mcb-brand' },
                h('span', { className: 'mcb-brandMark' }, icon('blueprint', 22)),
                h('div', { className: 'mcb-brandText' },
                  h('h2', { className: 'mcb-title' }, labelOf(t, 'app.title')),
                  tab !== 'home' && h('p', { className: 'mcb-subtitle' }, labelOf(t, 'app.subtitle')),
                ),
              ),
              h('div', { className: 'mcb-headerActions' },
                !editing && h('span', { className: 'mcb-chip' },
                  labelOf(t, 'brief.selected'), ' ',
                  h('strong', null, selectedKeys.size),
                ),
                h('button', {
                  type: 'button',
                  className: 'mcb-btn',
                  title: labelOf(t, 'brief.toggle'), 'aria-label': labelOf(t, 'brief.toggle'),
                  'aria-expanded': showBrief, disabled: !data,
                  'data-active': showBrief || undefined,
                  onClick: () => setShowBrief(v => !v),
                }, icon('copy', 14), h('span', { className: 'mcb-briefLabel' }, labelOf(t, 'brief.toggle'))),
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
            navigation(tabs),
            !editing && navigation(libraryTabs, true),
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
                h('button', { type: 'button', className: 'mcb-btn', 'data-variant': 'primary', disabled: awaitingTeam, onClick: doCopyBrief },
                  icon('copy', 14), labelOf(t, 'brief.copy')),
                awaitingTeam && teamStatus(),
                h('span', { className: 'mcb-hint', style: { margin: 0 } },
                  `${labelOf(t, 'brief.selected')}: ${Array.from(selectedKeys).sort().join(', ') || labelOf(t, 'brief.none')}`,
                ),
              ),
            ),
            h('div', { className: 'mcb-body' },
              editing && !data && h('div', { className: 'mcb-scroll' },
                h('div', { className: 'mcb-empty', role: 'status' }, loading ? labelOf(t, 'common.loading') :
                  h('button', { type: 'button', className: 'mcb-btn', onClick: refresh }, icon('refresh'), labelOf(t, 'common.refresh')))),
              tab === 'home' && data && h('section', { className: 'mcb-scroll mcb-home' },
                h('h3', null, labelOf(t, 'home.start')),
                help('home.guide'),
                h('div', { className: 'mcb-homeFields' },
                  quickField('mode', MODE_KEYS),
                  quickField('selection', SELECTION_KEYS),
                  quickField('reuse', REUSE_KEYS),
                  multiplayer && quickField('modelPolicy', MODEL_POLICIES),
                ),
                multiplayer && automaticModels && !mgmt.autoModels && help('models.disabled', true),
                multiplayer && settings.modelPolicy !== 'default' && modelNotice(),
                (custom || smart) && h('p', { className: 'mcb-hint', role: 'status' },
                  custom ? labelOf(t, `mgmt.mode.${mgmt.mode}`) : labelOf(t, 'estimate.proposal'), ' · ',
                  formatVars(labelOf(t, 'home.limits'), { agents: settings.projectLimit,
                    tokens: settings.tokenBudget ? formatNumber(settings.tokenBudget) : labelOf(t, 'home.noLimit') })),
                settings.mode === 'energy' && help(activeModeHelp),
                fixed && !matchingEstimate && teamStatus(),
                fixed && activePreview && !activePreview.policyError && h('p', { className: 'mcb-hint', role: 'status' }, fixedEstimate(activePreview)),
                settings.mode === 'master' && settings.projectLimit < 33 && help('home.masterLimit'),
                settings.reuse === 'specified' && !settings.selected.length && help('help.noneSelected'),
                h('div', { className: 'mcb-row mcb-homeLinks' },
                  h('button', { type: 'button', className: 'mcb-btn', 'data-variant': 'ghost',
                    onClick: () => showSettings(multiplayer && settings.modelPolicy === 'manual' ? 'models' : 'shortcuts') }, icon('gear', 14), labelOf(t, 'home.more')),
                  settings.reuse === 'specified' && h('button', { type: 'button', className: 'mcb-btn', 'data-variant': 'ghost',
                    onClick: () => browse() }, icon('folder', 14), labelOf(t, 'tab.browse'), ` (${selectedKeys.size})`)),
              ),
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
              tab === 'settings' && data && h('div', { className: 'mcb-settingsGrid', ref: advancedRef },
                h('div', { className: 'mcb-row', 'data-section': 'shortcuts', tabIndex: -1 },
                  ...[['mode', 'settings.budgetTitle'], ['models', 'home.modelPolicy'], ['presets', 'settings.presets'], ['team', 'home.team'],
                    ['estimate', 'estimate.title'], ['flow', 'settings.switches']].filter(([section]) => section !== 'models' || multiplayer).map(([section, key]) =>
                    h('button', { key: section, type: 'button', className: 'mcb-btn mcb-sm',
                      onClick: () => showSettings(section === 'team' && !custom ? 'mode' : section) }, labelOf(t, key))),
                  !custom && help('home.custom')),
                h('div', { className: 'mcb-settingsTop', 'data-section': 'mode', tabIndex: -1 },
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, labelOf(t, 'settings.modeTitle')),
                    h('p', { className: 'mcb-hint', style: { marginTop: 0 } }, labelOf(t, 'settings.modeHint')),
                    h('div', { className: 'mcb-choiceGrid' },
                      ...MODE_KEYS.map(mode => h('button', {
                        key: mode, type: 'button', className: 'mcb-choice',
                        'data-active': settings.mode === mode || undefined,
                        'aria-pressed': settings.mode === mode,
                        onClick: () => chooseMode(mode),
                      }, labelOf(t, `mode.${mode}`))),
                    ),
                    help(`help.${settings.mode}`, true),
                    help('settings.teamBoardHint'),
                  ),
                  h('section', { className: 'mcb-formCard', 'data-section':'budget', tabIndex:-1 },
                    h('h3', null, labelOf(t, 'settings.budgetTitle')),
                    h('div', { className: 'mcb-budgetGrid' },
                      policyField('parallelMode', PARALLEL_MODES),
                      ...[
                        ['projectLimit', 'settings.projectLimit', 'help.projectLimit', 1, 128],
                        ['maxAgents', 'settings.maxAgents', 'help.maxAgents', 1, 128],
                        ['tokenBudget', 'settings.tokenBudget', 'help.tokenBudget', 0, 100000000],
                      ].filter(([key]) => key !== 'maxAgents' || customParallel).map(([key, title, hintKey, min, max]) => h('div', { key },
                        h('span', { className: 'mcb-label' },
                          h('label', { htmlFor: `mcb-num-${key}` }, labelOf(t, title)),
                          h(HelpTip, { text: labelOf(t, hintKey), label: labelOf(t, title) })),
                        h('input', {
                          id: `mcb-num-${key}`, type: 'number', className: 'mcb-input',
                          min, max, value: settings[key],
                          onChange: e => patchSettings({ [key]: clampInt(e.target.value, min, max, settings[key]) }),
                        }),
                      )),
                      policyField('scheduling', SCHEDULES),
                      policyField('draftQuality', DRAFT_QUALITIES),
                    ),
                    help('parallel.live'),
                    h('div', { className: 'mcb-switchRow' },
                      h('div', null,
                        h('strong', null, labelOf(t, 'settings.autoBatch'),
                          h(HelpTip, { text: labelOf(t, 'help.autoBatch'), label: labelOf(t, 'settings.autoBatch') })),
                        help('help.autoBatch')),
                      h('button', {
                        type: 'button', role: 'switch', className: 'mcb-switch',
                        'aria-checked': !!settings.autoBatch, 'aria-label': labelOf(t, 'settings.autoBatch'),
                        onClick: () => patchSettings({ autoBatch: !settings.autoBatch }),
                      }),
                    ),
                    help('settings.budgetNote', true),
                  ),
                ),
                multiplayer && modelEditor(),
                custom && h('section', { className: 'mcb-formCard' },
                  h('h3', null, labelOf(t, 'mgmt.title'),
                    h(HelpTip, { text: labelOf(t, 'mgmt.hint'), label: labelOf(t, 'mgmt.title') })),
                  h('p', { className: 'mcb-hint', style: { marginTop: 0 } }, labelOf(t, 'mgmt.hint')),
                  h('div', { className: 'mcb-choiceGrid' },
                    ...MANAGE_MODES.map(mode => h('button', {
                      key: mode, type: 'button', className: 'mcb-choice',
                      'data-active': mgmt.mode === mode || undefined,
                      'aria-pressed': mgmt.mode === mode,
                      onClick: () => patchManagement({ mode }),
                    }, labelOf(t, `mgmt.mode.${mode}`))),
                  ),
                  help(`mgmt.help.${mgmt.mode}`),
                  h('div', { className: 'mcb-collapseBody', style: { marginTop: 10 } },
                    h('div', { className: 'mcb-collapseHead' },
                      h(CollapseButton, {
                        open: openGroups.manageMore,
                        label: labelOf(t, 'mgmt.more'),
                        toggle: () => toggleGroup('manageMore'),
                        children: [
                          labelOf(t, 'mgmt.more'),
                          automaticModels && ' · ' + labelOf(t, mgmt.autoModels ? 'mgmt.routeOn' : 'mgmt.routeOff'),
                          ' · ',
                          formatVars(labelOf(t, 'mgmt.locks'), {
                            counts: mgmt.countLocks.length,
                            models: mgmt.modelLocks.length,
                          }),
                        ],
                      })),
                    openGroups.manageMore && h('div', null,
                      ...[
                        ['dynamic', 'mgmt.dynamic', 'mgmt.help.dynamic'],
                        ['addRoles', 'mgmt.addRoles', 'mgmt.help.addRoles'],
                        ['askBudget', 'mgmt.askBudget', 'mgmt.help.askBudget'],
                        ['showPlan', 'mgmt.showPlan', 'mgmt.help.showPlan'],
                      ].map(([key, title, tip]) => h(ToggleRow, {
                        key, label: labelOf(t, title), tip: labelOf(t, tip),
                        checked: mgmt[key], onToggle: () => patchManagement({ [key]: !mgmt[key] }),
                        disabled: key === 'showPlan' && mgmt.mode === 'assisted',
                      })),
                    ),
                  ),
                ),
                h('section', { className: 'mcb-formCard', 'data-section': 'presets', tabIndex: -1 },
                  h('h3', null, labelOf(t, 'settings.presets')),
                  help('settings.presetHint'),
                  h('div', { className: 'mcb-presetBar' },
                    h('div', { className: 'mcb-presetPick' },
                      h('label', { className: 'mcb-label', htmlFor: 'mcb-preset-select' }, labelOf(t, 'settings.presets')),
                      h('select', {
                        id: 'mcb-preset-select', className: 'mcb-select', value: selectedPreset,
                        onChange: e => setSelectedPreset(e.target.value),
                      },
                        h('option', { value: '' }, labelOf(t, 'common.none')),
                        ...presets.map(item => h('option', { key: item.name, value: item.name }, item.name)),
                      ),
                    ),
                    h('button', {
                      type: 'button', className: 'mcb-btn', disabled: !preset || !!busy,
                      onClick: () => doLoadPreset(selectedPreset),
                    }, labelOf(t, 'settings.presetLoad')),
                    h('button', {
                      type: 'button', className: 'mcb-btn mcb-sm', 'data-variant': 'danger',
                      disabled: !preset || !!busy, onClick: () => doDeletePreset(selectedPreset),
                    }, icon('trash', 12), labelOf(t, 'settings.presetDelete')),
                  ),
                  h('div', { className: 'mcb-presetBar', style: { marginTop: 8 } },
                    h('div', { className: 'mcb-presetName' },
                      h('label', { className: 'mcb-label', htmlFor: 'mcb-preset-name' }, labelOf(t, 'settings.presetName')),
                      h('input', {
                        id: 'mcb-preset-name', className: 'mcb-input', maxLength: 40, value: presetName,
                        placeholder: labelOf(t, 'settings.presetName'),
                        onChange: e => setPresetName(e.target.value),
                      }),
                    ),
                    h('button', {
                      type: 'button', className: 'mcb-btn', 'data-variant': 'primary',
                      disabled: !!busy || !presetName.trim() || !!teamError || !!fixedError || fixedPending, onClick: doSavePreset,
                    }, icon('check', 12), labelOf(t, 'settings.presetSave')),
                  ),
                  !presets.length && help('settings.presetEmpty'),
                ),
                custom && h('section', { className: 'mcb-formCard mcb-teamPanel', 'data-section': 'team', tabIndex: -1 },
                  h('div', { className: 'mcb-teamHead' },
                    h('h3', { style: { margin: 0 } }, labelOf(t, 'team.title')),
                    h('div', { className: 'mcb-row' },
                      h('button', {
                        type: 'button', className: 'mcb-btn mcb-sm', 'data-variant': 'primary',
                        title: labelOf(t, 'team.example30Hint'), disabled: awaitingTeam,
                        onClick: () => applySuggestedTeam('large'),
                      }, icon('plus', 12), labelOf(t, 'team.example30')),
                      h('button', {
                        type: 'button', className: 'mcb-btn mcb-sm', disabled: automatic || !!mgmt.countLocks.length,
                        onClick: () => patchSettings({ customTeam: {} }),
                      }, labelOf(t, 'team.reset')),
                    ),
                  ),
                  help('team.example30Hint'),
                  h('div', { className: 'mcb-suggestRow' },
                    h('span', { className: 'mcb-label', style: { margin: 0 } }, labelOf(t, 'mgmt.suggestTitle')),
                    ...[['small', 'mgmt.small'], ['normal', 'mgmt.normal'], ['large', 'mgmt.large']].map(([size, title]) =>
                      h('button', {
                        key: size, type: 'button', className: 'mcb-btn mcb-sm',
                        disabled: awaitingTeam, onClick: () => applySuggestedTeam(size),
                      }, labelOf(t, title))),
                  ),
                  help('team.recommendNote'),
                  h('div', { className: 'mcb-leadRow' },
                    h('span', { className: 'mcb-roleName' },
                      h('strong', null, labelOf(t, 'team.lead')),
                      h(HelpTip, { text: labelOf(t, 'job.lead'), label: labelOf(t, 'team.lead') })),
                    h('span', { className: 'mcb-leadFixed' }, '1')),
                  !awaitingTeam && h('div', { className: 'mcb-progress', 'aria-hidden': true },
                    h('div', {
                      className: 'mcb-progressFill', 'data-over': used > settings.projectLimit || undefined,
                      style: { width: `${Math.min(100, Math.round(used / Math.max(1, settings.projectLimit) * 100))}%` },
                    })),
                  awaitingTeam ? teamStatus() : h('strong', { style: { fontSize: 13 }, 'aria-live': 'polite' },
                    formatVars(labelOf(t, 'team.count'), { used, limit: settings.projectLimit })),
                  used > 1 && help('team.depth'),
                  !!(mgmt.countLocks.length || mgmt.modelLocks.length) && h('div', { className: 'mcb-lockBadges' },
                    mgmt.countLocks.map(key => h('span', { key: 'c-' + key, className: 'mcb-chip' },
                      icon('lock', 11), labelOf(t, `team.${key}`), ' ', awaitingTeam ? '—' : assigned[key])),
                    mgmt.modelLocks.map(key => h('span', { key: 'm-' + key, className: 'mcb-chip' },
                      icon('gear', 11), labelOf(t, `team.${key}`), ' ',
                      labelOf(t, settings.roleModels[key] ? 'mgmt.modelLockedCustom' : 'mgmt.modelLockedFollow'))),
                  ),
                  help('team.zeroHint'),
                  teamError && h(React.Fragment, null,
                    h('p', { role: 'alert', className: 'mcb-assignmentError' }, teamError),
                    h('div', { className: 'mcb-fixRow' },
                      teamFix && h('button', {
                        type: 'button', className: 'mcb-btn mcb-sm', 'data-variant': 'primary',
                        onClick: () => patchSettings(teamFix.patch),
                      }, teamFix.label),
                      used > 1 && h('button', {
                        type: 'button', className: 'mcb-btn mcb-sm',
                        disabled: !!mgmt.countLocks.length, onClick: () => patchSettings({ customTeam: normalizeTeam({}) }),
                      }, labelOf(t, 'team.fixZero'))),
                  ),
                  !teamError && !settings.research && assigned.researchers > 0
                    && help('team.researchOffNote', true),
                  ...STAGES.map(stage => h('div', {
                    key: stage.id, className: 'mcb-stageBlock', 'data-open': !!openStages[stage.id],
                  },
                    h('div', { className: 'mcb-stageHead' },
                      h('div', { className: 'mcb-row', style: { gap: 2 } },
                        h(CollapseButton, {
                          open: !!openStages[stage.id],
                          label: labelOf(t, `team.stage.${stage.id}`),
                          toggle: () => toggleStage(stage.id),
                        }),
                        h('span', { className: 'mcb-stageName' }, labelOf(t, `team.stage.${stage.id}`)),
                        h('span', { className: 'mcb-hint', style: { marginLeft: 8 } }, labelOf(t, `team.stageHint.${stage.id}`))),
                      !awaitingTeam && h('span', { className: 'mcb-chip' },
                        formatVars(labelOf(t, 'team.stageCount'), { count: sizes[stage.id] })),
                    ),
                    openStages[stage.id] && h('div', { className: 'mcb-stageRoles' },
                      ...stage.roles.map(key => {
                        const hasModels = settings.roleModels[key] || settings.seatModels[key]
                        const countLocked = mgmt.countLocks.includes(key)
                        const modelLocked = mgmt.modelLocks.includes(key)
                        return h('div', { key, className: 'mcb-roleRow' },
                            h('span', { className: 'mcb-roleName' },
                              h('label', { htmlFor: `mcb-role-${key}` }, labelOf(t, `team.${key}`)),
                              h(HelpTip, { text: labelOf(t, `job.${key}`), label: labelOf(t, `team.${key}`) })),
                            h('div', { className: 'mcb-roleTools' },
                              h('button', {
                                type: 'button', className: 'mcb-lockBtn',
                                'data-active': countLocked || undefined,
                                'aria-pressed': countLocked,
                                'aria-label': labelOf(t, countLocked ? 'mgmt.countUnlock' : 'mgmt.countLock')
                                  + ' · ' + labelOf(t, `team.${key}`),
                                title: labelOf(t, countLocked ? 'mgmt.countLockHint' : 'mgmt.countUnlockHint'),
                                disabled: awaitingTeam, onClick: () => toggleCountLock(key),
                              }, icon(countLocked ? 'lock' : 'unlock', 12)),
                              h('button', {
                                type: 'button', className: 'mcb-btn mcb-sm mcb-modelBtn',
                                'data-active': !!hasModels || undefined,
                                'aria-label': `${labelOf(t, 'settings.modelToggle')} · ${labelOf(t, `team.${key}`)}`,
                                title: labelOf(t, hasModels ? 'settings.modelCustom' : 'home.modelPolicy'),
                                onClick: () => { setModelRole(key); setModelSeat(null); showSettings('models') },
                              }, icon('gear', 11), labelOf(t, 'settings.modelToggle')),
                              h('button', {
                                type: 'button', className: 'mcb-lockBtn',
                                'data-active': modelLocked || undefined,
                                'aria-pressed': modelLocked,
                                'aria-label': labelOf(t, modelLocked ? 'mgmt.modelUnlock' : 'mgmt.modelLock')
                                  + ' · ' + labelOf(t, `team.${key}`),
                                title: labelOf(t, modelLocked ? 'mgmt.modelLockHint' : 'mgmt.modelUnlockHint'),
                                disabled: awaitingTeam, onClick: () => toggleModelLock(key),
                              }, icon(modelLocked ? 'lock' : 'unlock', 12)),
                              h('input', {
                                id: `mcb-role-${key}`, className: 'mcb-input mcb-roleNum', type: 'number', disabled: countLocked || awaitingTeam,
                                min: 0, max: Math.max(0, settings.projectLimit - 1), value: awaitingTeam ? '' : assigned[key], placeholder: '—',
                                'aria-label': labelOf(t, `team.${key}`),
                                onChange: e => !awaitingTeam && patchSettings({
                                  customTeam: Object.assign({}, assigned, {
                                    [key]: clampInt(e.target.value, 0, Math.max(0, settings.projectLimit - 1), 0),
                                  }),
                                }),
                              }),
                            ),
                        )
                      }),
                    ),
                  )),
                ),
                custom && h('section', { className: 'mcb-formCard' },
                  h('h3', null, labelOf(t, 'fusion.title'),
                    h(HelpTip, { text: labelOf(t, 'fusion.hint'), label: labelOf(t, 'fusion.title') })),
                  h('p', { className: 'mcb-hint', style: { marginTop: 0 } }, labelOf(t, 'fusion.hint')),
                  h('div', { className: 'mcb-choiceGrid' },
                    ...FUSION_MODES.map(mode => h('button', {
                      key: mode, type: 'button', className: 'mcb-choice',
                      'data-active': mgmt.fusionMode === mode || undefined,
                      'aria-pressed': mgmt.fusionMode === mode,
                      onClick: () => patchManagement({ fusionMode: mode }),
                    }, labelOf(t, `fusion.mode.${mode}`))),
                  ),
                  help(`fusion.help.${mgmt.fusionMode}`),
                  h('div', { className: 'mcb-collapseBody', style: { marginTop: 10 } },
                    h('div', { className: 'mcb-collapseHead' },
                      h(CollapseButton, {
                        open: openGroups.fusionScopes,
                        label: labelOf(t, 'fusion.scopesTitle'),
                        toggle: () => toggleGroup('fusionScopes'),
                        children: [
                          labelOf(t, 'fusion.scopesTitle'),
                          ' · ',
                          mgmt.fusionScopes.length,
                          '/',
                          FUSION_SCOPES.length,
                        ],
                      })),
                    openGroups.fusionScopes && h('div', { className: 'mcb-stack', style: { gap: 8 } },
                      help('fusion.scopeHelp'),
                      h('button',{type:'button',className:'mcb-btn mcb-sm',disabled:mgmt.fusionScopes.length===9,
                        onClick:()=>patchManagement({fusionScopes:FUSION_SCOPES.slice()})},labelOf(t,'fusion.all')),
                      h('div', { className: 'mcb-scopeGrid' },
                        ...FUSION_SCOPES.map(key => h('button', {
                          key, type: 'button', className: 'mcb-scopeBtn',
                          'data-active': mgmt.fusionScopes.includes(key) || undefined,
                          'aria-pressed': mgmt.fusionScopes.includes(key),
                          onClick: () => toggleFusionScope(key),
                        }, labelOf(t, `fusion.scope.${key}`), icon(mgmt.fusionScopes.includes(key) ? 'check' : 'plus', 12))),
                      ),
                      ...[
                        ['reusePanel', 'fusion.reusePanel', 'fusion.help.reusePanel'],
                        ['keepDecisions', 'fusion.keepDecisions', 'fusion.help.keepDecisions'],
                        ['askConflict', 'fusion.askConflict', 'fusion.help.askConflict'],
                      ].map(([key, title, tip]) => h(ToggleRow, {
                        key, label: labelOf(t, title), tip: labelOf(t, tip),
                        checked: mgmt[key], onToggle: () => patchManagement({ [key]: !mgmt[key] }),
                      })),
                    ),
                  ),
                  h('div', { className: 'mcb-collapseBody', style: { marginTop: 8 } },
                    h('div', { className: 'mcb-collapseHead' },
                      h(CollapseButton, {
                        open: openGroups.fusionCollab,
                        label: labelOf(t, 'fusion.collabTitle'),
                        toggle: () => toggleGroup('fusionCollab'),
                        children: [
                          labelOf(t, 'fusion.collabTitle'),
                          ' · ',
                          Object.keys(mgmt.collaboration).length,
                          '/',
                          COLLAB_KEYS.length,
                        ],
                      })),
                    openGroups.fusionCollab && h('div', { className: 'mcb-stack', style: { gap: 6 } },
                      help('fusion.collabHint'),
                      help('fusion.help.split'),
                      help('fusion.help.compete'),
                      help('fusion.help.hybrid'),
                      h('div', { className: 'mcb-collabGrid' },
                        ...COLLAB_KEYS.map(key => {
                          const effective = mgmt.collaboration[key] || DEFAULT_COLLAB[key]
                          return h('div', { key, className: 'mcb-collabRow' },
                            h('span', null, labelOf(t, `fusion.scope.${key}`),
                              h(HelpTip, { text: labelOf(t, `fusion.help.${effective}`), label: labelOf(t, `fusion.scope.${key}`) })),
                            h('select', {
                              className: 'mcb-select',
                              'aria-label': labelOf(t, `fusion.scope.${key}`),
                              value: mgmt.collaboration[key] || '',
                              onChange: e => setCollaboration(key, e.target.value),
                            },
                              h('option', { value: '' }, formatVars(labelOf(t, 'fusion.collabDefault'), {
                                name: labelOf(t, `fusion.collab.${effective}`),
                              })),
                              ...COLLAB_MODES.map(mode => h('option', { key: mode, value: mode },
                                labelOf(t, `fusion.collab.${mode}`))),
                            ),
                          )
                        }),
                      ),
                    ),
                  ),
                ),
                h('section', { className: 'mcb-formCard', 'data-section': 'estimate', tabIndex: -1 },
                  h('h3', null, labelOf(t, 'estimate.title')),
                  custom && mgmt.mode!=='manual' && help('mgmt.previewNote',true),
                  h('div', { 'aria-live': 'polite' },
                    teamError ? h('p', { className: 'mcb-assignmentError' }, teamError) :
                      estimateError ? h('div', null,
                        h('p', { role: 'alert', className: 'mcb-assignmentError' },
                          formatVars(labelOf(t, 'estimate.error'), { message: estimateError })),
                        h('div', { className: 'mcb-fixRow' },
                          h('button', {
                            type: 'button', className: 'mcb-btn mcb-sm',
                            onClick: retryEstimate,
                          }, icon('refresh', 12), labelOf(t, 'common.refresh')),
                          !settings.autoBatch && h('button', {
                            type: 'button', className: 'mcb-btn mcb-sm',
                            onClick: () => patchSettings({ autoBatch: true }),
                          }, labelOf(t, 'team.fixBatch')))) :
                        currentEstimate ? currentEstimate.map(row => {
                          if (row.policyError || row.needsProposal || row.mode === 'smart' || FIXED_TEAMS.includes(row.mode)) {
                            const summary = row.policyError || (row.needsProposal || row.mode === 'smart'
                              ? labelOf(t, 'estimate.proposal') : fixedEstimate(row, true))
                            return h('div', { key: row.mode, className: 'mcb-estimateBlock' },
                              h('div', { className: 'mcb-estimate' },
                                h('strong', null, labelOf(t, `mode.${row.mode}`)),
                                h('span', null, summary)),
                              !row.policyError && row.budgetExceeded && h('p', { className: 'mcb-estimateWarn' }, labelOf(t, 'estimate.exceed')))
                          }
                          const isCustom = row.mode === 'custom'
                          const extraSeats = row.extraSeats ?? (isCustom ? localFusionPreview(normalizeTeam(row.team || assigned), mgmt).extraSeats : 0)
                          return h('div', { key: row.mode, className: 'mcb-estimateBlock' },
                            h('div', { className: 'mcb-estimate' },
                              h('strong', null, labelOf(t, `mode.${row.mode}`)),
                              h('span', null,
                                row.overBudget ? labelOf(t, 'team.adjust') : [
                                  formatVars(labelOf(t, 'help.team'), { people: row.headcount, drafts: row.variants }),
                                  isCustom ? null : [
                                    row.fuse_role && labelOf(t, 'help.fusion'),
                                    labelOf(t, row.independent_review ? 'help.reviewOn' : 'help.reviewOff'),
                                  ].filter(Boolean).join(' · '),
                                ].filter(Boolean).join(' · ')),
                            ),
                            isCustom && h('div', { className: 'mcb-estimateDetails' },
                              h('div', null, teamText(row.team || assigned)),
                              typeof row.batchCount === 'number' && h('div', null,
                                formatVars(labelOf(t, 'estimate.batches'), { count: row.batchCount })),
                              row.stageBatches && h('div', null,
                                formatVars(labelOf(t, 'estimate.stageBatches'), row.stageBatches)),
                              typeof row.peak === 'number' && h('div', null,
                                formatVars(labelOf(t, isCustom ? 'estimate.peakV14' : 'estimate.peak'), { count: row.peak })),
                              isCustom && h('div', null,
                                formatVars(labelOf(t, 'estimate.extraSeats'), { count: extraSeats }),
                                typeof row.extraSeats !== 'number' ? ' · ' + labelOf(t, 'estimate.localExtra') : ''),
                              isCustom && typeof row.fusionCalls === 'number' && h('div', null,
                                formatVars(labelOf(t, 'estimate.extraCalls'), { count: row.fusionCalls })),
                              typeof row.tokenEstimate === 'number' && h('div', null,
                                formatVars(labelOf(t, 'estimate.tokens'), { count: formatNumber(row.tokenEstimate) })
                                + (row.cost && COST_KEYS[row.cost]
                                  ? ` · ${labelOf(t, `estimate.cost.${row.cost}`)}` : '')),
                              row.budgetExceeded && h('p', { className: 'mcb-estimateWarn' }, labelOf(t, 'estimate.exceed')),
                            ),
                          )
                        }) : labelOf(t, 'common.loading')),
                ),
                h('div', { className: 'mcb-settingsBottom', 'data-section': 'flow', tabIndex: -1 },
                  h('div', { className: 'mcb-stack' },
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
                      help(`help.${settings.reuse}`, true),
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
                    h('section', { className: 'mcb-formCard' },
                      h('h3', null, labelOf(t, 'settings.selected'), ' (', settings.selected.length, ')'),
                      !settings.selected.length ? help('settings.selectedEmpty') : h('div', { className: 'mcb-selectedList' },
                        ...settings.selected.map(key => h('div', { key, className: 'mcb-selectedRow' },
                          h('span', { style: { overflowWrap: 'anywhere' } }, key),
                          h('button', { type: 'button', className: 'mcb-btn mcb-sm', disabled: !!busy, onClick: () => {
                            const [library, id] = key.split(':'); doUse({ library, id })
                          } }, labelOf(t, 'settings.removeSelected')),
                        ))),
                      h('button', { type: 'button', className: 'mcb-btn', onClick: () => browse() }, labelOf(t, 'lib.browse')),
                    ),
                    h('section', { className: 'mcb-formCard' },
                      h('h3', null, labelOf(t, 'settings.github')),
                      h('input', {
                        className: 'mcb-input', value: settings.github || '', 'data-section': 'github', 'aria-invalid': !!invalidRepo,
                        'aria-label': labelOf(t, 'settings.github'),
                        placeholder: labelOf(t, 'common.urlHint'),
                        onChange: e => patchSettings({ github: e.target.value }),
                      }),
                      settings.github && !validUrl(settings.github) ? help('sync.invalidUrl', true) : help('help.github'),
                    ),
                  ),
                  h('section', { className: 'mcb-formCard' },
                    h('h3', null, labelOf(t, 'settings.switches')),
                    h('div', { className: 'mcb-numRow' },
                      ...[
                        ['variants', labelOf(t, 'settings.variants'), 1, 4],
                        ['retries', labelOf(t, 'settings.retries'), 0, 3],
                      ].filter(([key]) => key !== 'variants' || (custom && automatic)).map(([key, title, min, max]) => h('div', { key },
                        h('label', { className: 'mcb-label', htmlFor: `mcb-num-${key}` }, title),
                        h('input', {
                          id: `mcb-num-${key}`, type: 'number', className: 'mcb-input',
                          min, max, value: settings[key],
                          onChange: e => patchSettings({ [key]: clampInt(e.target.value, min, max, settings[key]) }),
                        }),
                      )),
                    ),
                    help(custom ? (automatic ? 'team.autoHint' : 'team.budgetHint') : 'help.numbers', true),
                    (fixed || settings.mode === 'ask') && help('help.fixed'),
                    custom && !awaitingTeam && h('strong', { style: { fontSize: 12 } }, teamText(assigned)),
                    ...[
                      ['research', 'settings.research'],
                      ['extract', 'settings.extract'],
                      ['independentReview', 'settings.independentReview'],
                      ['split', 'settings.split'],
                      ['memory', 'settings.memory'],
                    ].filter(([key]) => !custom || automatic || key !== 'independentReview').map(([key, labelKey]) => h('div', { key, className: 'mcb-switchRow' },
                      h('div', null, h('strong', null, labelOf(t, labelKey)), help(`help.${key}`)),
                      h('button', {
                        type: 'button', role: 'switch', className: 'mcb-switch',
                        'aria-checked': !!settings[key], 'aria-label': labelOf(t, labelKey),
                        onClick: () => patchSettings({ [key]: !settings[key] }),
                      }),
                    )),
                  ),
                ),
              ),
              editing && h('footer', { className: 'mcb-saveBar' },
                h('div', null, issue ? h('div', { role: 'alert', className: 'mcb-assignmentError' },
                  issue, ' ', (validationError || saveError) && h('button', {
                    type: 'button', className: 'mcb-btn mcb-sm',
                    onClick: () => fixed && estimateError ? retryEstimate() : showSettings(fixedError ? 'budget' : teamError ? 'team' : invalidRepo ? 'github' : saveError && multiplayer && missingCount ? 'models' : custom ? 'team' : 'mode'),
                  }, labelOf(t, fixed && estimateError ? 'team.retry' : 'home.fix'))) :
                  tab === 'settings' ? help('help.save') : awaitingTeam ? teamStatus() : estimateWarning ?
                    h('div', { role: 'status', className: 'mcb-assignmentError' }, estimateWarning, ' ',
                      h('button', { type: 'button', className: 'mcb-btn mcb-sm', onClick: () => showSettings('estimate') },
                        labelOf(t, 'estimate.title'))) : help('home.cost'),
                  settingsDirty && help('settings.unsaved')),
                h('div', { className: 'mcb-row' },
                  h('button', { type: 'button', className: 'mcb-btn', onClick: closeWorkshop }, labelOf(t, 'common.close')),
                  h('button', { type: 'button', className: 'mcb-btn', 'data-variant': 'primary',
                    disabled: !!busy || loading || !data || !settingsDirty || !!validationError || fixedPending, onClick: doSaveSettings },
                    icon('check', 14), labelOf(t, 'settings.save'))),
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
