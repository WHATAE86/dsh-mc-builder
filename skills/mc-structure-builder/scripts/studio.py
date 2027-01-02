"""MC Studio local state, owner UI actions and compact agent-facing queries.

The shared library is data only. User preferences, favourites, and unpublished
candidates never live in the plugin checkout or in the public repository.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid

from mcgen import catalog, components, repository
from studio_policy import normalize_management, management_summary
from studio_budget import (LEGACY as LEGACY_ROLES, MAX_PROJECT as TEAM_MAX,
                           ROLE_KEYS as TEAM_ROLES, normalize_team, summary,
                           validate_allocation)

PLUGIN = Path(__file__).resolve().parents[3]
URL = 'https://github.com/WHATAE86/mc-building-library.git'
DEFAULT = dict(mode='ask', reuse='original', selection='auto', maxAgents=6, variants=3, retries=3,
               research=True, extract=False, independentReview=True, split=True, memory=True,
               github=URL, selected=[], customTeam={})
V13_DEFAULT = dict(projectLimit=30, autoBatch=True, tokenBudget=0, roleModels={},management={})
RUN_DEFAULTS = dict(modelPolicy='default',seatModels={},parallelMode='custom',draftQuality='auto',scheduling='dependencies')
RUN_OPTIONS = dict(modelPolicy=('default','auto','quality','speed','economy','manual'),
                   parallelMode=('custom','save','balanced','fast','host'),
                   draftQuality=('auto','quick','standard','fine','high'),scheduling=('dependencies','batch'))
V13_KEYS = frozenset(V13_DEFAULT) | RUN_DEFAULTS.keys()
OPTIONS = {'mode':('ask','energy','standard','premium','master','smart','custom'),
           'reuse':('mixed','reuse','original','specified'), 'selection':('auto','manual')}
LIMITS = {'maxAgents':(1,TEAM_MAX),'variants':(1,4),'retries':(0,3),
          'projectLimit':(1,TEAM_MAX),'tokenBudget':(0,100_000_000)}
PRESET_FIELDS = ('mode','maxAgents','projectLimit','autoBatch','tokenBudget','roleModels',
                 'customTeam','variants','independentReview','retries','research','management',*RUN_DEFAULTS)
_MODEL_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/@+-]{0,127}$')
_MODEL_FORBIDDEN = re.compile(r'(?i)(secret|password|api[_-]?key|bearer|sk-|://|\.\.|[\s;|&$<>`\'"\\\x00-\x1f])')


def home():
    return Path(os.environ.get('MC_STUDIO_HOME') or Path(os.environ.get('DSH_HOME') or Path.home()/'.dsh')/'mc-builder'/'studio').resolve()


def _defaults():
    """Fresh default values for settings fields introduced in v1.3."""
    return dict(projectLimit=30, autoBatch=True, tokenBudget=0, roleModels={},management=normalize_management())


def _view(settings):
    """Migrate old preferences without activating custom routes for a fixed team."""
    base={**_defaults(), **RUN_DEFAULTS,'seatModels':{},**settings}
    # Technical choices are project decisions, not user preferences. Never edit
    # an existing project's task list or a stored profile as a side effect of reading.
    base.update(draftQuality='auto',scheduling='dependencies',autoBatch=True)
    # Project plans keep their frozen routes. New projects never inherit hidden
    # overrides from a 1.7 profile or an imported team preset.
    mgmt=base['management']
    automatic=base['modelPolicy']=='auto' and mgmt.get('autoModels',True)
    base.update(modelPolicy='auto' if automatic else 'default',roleModels={},seatModels={},
                management={**mgmt,'modelLocks':[],'autoModels':automatic})
    return base


def _extended(raw):
    """Legacy 4-key configs without new fields keep their original maxAgents semantics."""
    if V13_KEYS & set(raw):
        return True
    team = raw.get('customTeam')
    return isinstance(team,dict) and bool(set(team)-set(LEGACY_ROLES))


def _validate_role_models(models):
    from studio_routes import normalize_roles
    return normalize_roles(models)


def _settings(raw, *, extended=None, strict_team=True):
    if not isinstance(raw,dict) or set(raw)-(DEFAULT.keys() | V13_KEYS):
        raise ValueError('未知工坊设置')
    if extended is None:
        extended = _extended(raw)
    settings = {**DEFAULT, 'selected':[], 'customTeam':{}, **raw}
    if extended:
        settings = {**_defaults(), **settings}
    for key, default in DEFAULT.items():
        v = settings[key]
        if type(v) is not type(default) or (key in OPTIONS and v not in OPTIONS[key]):
            raise ValueError('设置无效：'+key)
        if key in LIMITS and not LIMITS[key][0] <= v <= LIMITS[key][1]:
            raise ValueError('设置超限：'+key)
    if settings['github']:
        repository._validate_url(settings['github'])
    if extended:
        for key, default in V13_DEFAULT.items():
            if key in settings and type(settings[key]) is not type(default):
                raise ValueError('设置无效：'+key)
            if key in LIMITS and not LIMITS[key][0] <= settings[key] <= LIMITS[key][1]:
                raise ValueError('设置超限：'+key)
        settings['roleModels'] = _validate_role_models(settings['roleModels'])
        for key, choices in RUN_OPTIONS.items():
            if key in settings and settings[key] not in choices:raise ValueError('未知执行选项：'+key)
        if 'seatModels' in settings:
            from studio_routes import normalize_seats
            settings['seatModels']=normalize_seats(settings['seatModels'])
        settings['management'] = normalize_management(settings['management'])
        if 'fusionPhases' in settings['management']:
            raise ValueError('主管决定的阶段只保存在当前项目')
        if settings['customTeam']:
            settings['customTeam'] = normalize_team(settings['customTeam'])
            if strict_team and settings['mode']=='custom':
                if settings['management']['mode']=='manual':
                    management_summary(settings['customTeam'],settings)
                else:
                    locked=sum(settings['customTeam'][j] for j in settings['management']['countLocks'])
                    if locked+1>settings['projectLimit']:raise ValueError('已锁定人数超过项目上限')
    elif settings['customTeam']:
        from studio_team import validate_team
        validate_team(settings['customTeam'], settings['maxAgents'] if settings['mode']=='custom' else 8)
    if len(settings['selected']) > 64 or any(not isinstance(key,str) or len(key)>129 or key.count(':')!=1 for key in settings['selected']):
        raise ValueError('最多选 64 件，标识为 库:构件')
    return settings


def _preset_name(raw):
    if not isinstance(raw,str) or not 1 <= len(raw.strip()) <= 40:
        raise ValueError('请输入 1–40 个字符的方案名称')
    name = raw.strip()
    if any(c in name for c in '/\\:*?"<>|') or name in ('.','..') or not name.isprintable():
        raise ValueError('方案名称不能包含路径或特殊符号')
    return name


def _preset_settings(settings):
    view = _view(settings)
    result = {key:view[key] for key in PRESET_FIELDS}
    result['roleModels'] = _validate_role_models(result['roleModels'])
    result['customTeam'] = normalize_team(result['customTeam']) if result['customTeam'] else {}
    return result


def _validate_saved_tier(settings):
    # Old profiles must remain readable even when a previous cap needs adjustment.
    from studio_tiers import TIERS, allocation
    if settings['mode'] in TIERS:
        allocation(settings['mode'],settings)


def _absolute(value):
    if isinstance(value, str):
        value = value.strip().removeprefix('"').removesuffix('"')
    if not isinstance(value,str) or not Path(value).is_absolute() or value.startswith(('\\\\','//')):
        raise ValueError('请输入本机绝对路径')
    return Path(value)


def _public(record):
    return record['status'] in ('verified','featured')


def _preview(root, cid):
    p = root/'previews'/(cid+'.png')
    if not p.is_file() or p.is_symlink() or p.stat().st_size>524288:
        return ''
    return 'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode('ascii')


class Studio:
    def __init__(self, store=None, plugin=PLUGIN):
        self.home = Path(store or home()).resolve()
        self.plugin = Path(plugin).resolve()
        self.file = self.home/'studio.json'
        self.data = {'mounts':[], 'ignored':[], 'favorites':[], 'settings':{}, 'trash':[]}
        if self.file.exists():
            self.data.update(json.loads(self.file.read_text(encoding='utf8')))
            # Older versions could persist sparse preferences. Preserve their implied defaults.
            self.data['settings'] = dict({'reuse':'mixed','extract':True,'retries':1}, **self.data['settings'])
        self.data.setdefault('presets', [])
        self.settings = _settings(self.data['settings'])
        self.personal = self.home/'personal'
        self.roots = {}
        self.libs = {}
        self.warnings = []

    def save(self):
        self.data['settings'] = self.settings
        self.home.mkdir(parents=True,exist_ok=True)
        catalog._atomic_write(self.file, json.dumps(self.data,ensure_ascii=False,indent=2).encode())

    def discover(self):
        roots = [self.personal, *map(Path,self.data['mounts']), self.plugin.parent/'mc-building-library']
        portable = self.plugin/'libraries'
        if portable.is_dir():
            roots += [portable,*sorted(portable.iterdir())]
        for root in roots:
            if str(root) in self.data['ignored'] or not (root/'library.json').is_file():
                continue
            try:
                data = catalog.scan(root)
                key = data['id']
                if root!=self.personal and key=='personal':
                    raise ValueError('personal 是本机保留库名')
                if key in self.libs:
                    continue
                self.libs[key],self.roots[key]=data,root
            except (ValueError,OSError) as e:
                self.warnings.append(str(e)[:240])
        return self

    def item(self, lib, cid):
        for item in self.libs[lib]['items']:
            if item['id']==cid:
                return item
        raise ValueError('构件不存在或已移除')

    def describe(self, lib, item, full=False):
        key = lib+':'+item['id']
        result = {k:v for k,v in item.items() if k!='recipe'}
        result.update(library=lib,favorite=key in self.data['favorites'],selected=key in self.settings['selected'],
                      preview=_preview(self.roots[lib],item['id']))
        result['revision'] = self.revision(lib, item)
        if full:
            recipe=item['recipe']
            result['recipe'] = recipe if recipe['kind']!='snapshot' else {'kind':'snapshot','params':{'size':recipe['params'].get('size'),'blocks':len(recipe['params'].get('blocks',[]))}}
        return result

    def revision(self, lib, item):
        return hashlib.sha256(catalog._canonical_json([str(self.roots[lib]), item])).hexdigest()

    def _trash_path(self, token):
        if not isinstance(token, str) or len(token)!=32 or any(c not in '0123456789abcdef' for c in token):
            raise ValueError('回收站记录无效')
        path = self.home/'trash'/(token+'.json')
        catalog._check_ancestors(path)
        return path

    def recycle(self, lib, cid, payload, *, restoring=False):
        """Keep recovery bytes outside the library; restore only to the original mount."""
        if payload.get('confirmed') is not True:
            raise ValueError('请先确认操作')
        root = self.roots[lib]
        catalog._check_ancestors(root)
        if not os.access(root, os.W_OK):
            raise ValueError('构件库只读')
        meta, index, items, raws = catalog._load_library(root)
        if meta['id'] != lib: raise ValueError('构件库已改变，请刷新')
        records = self.data['trash']
        if restoring:
            token = payload['token']
            path = self._trash_path(token)
            entry = next((e for e in records if e['token']==token and e['library']==lib and e['root']==str(root)),None)
            if not entry: raise ValueError('请先重新连接原构件库，或刷新回收站')
            backup = catalog._read_limited(path, 2*1024*1024, '回收站')
            if hashlib.sha256(backup).hexdigest()!=entry['digest']: raise ValueError('回收站备份损坏')
            doc = json.loads(backup)
            raw = base64.b64decode(doc['raw'],validate=True)
            png = base64.b64decode(doc['png'],validate=True) if doc['png'] else None
            item = catalog._loads_json(raw,'构件')
            catalog._validate_component(item)
            cid = item['id']
            if cid!=entry['id'] or cid in index or len(index)>=catalog.MAX_ITEMS:
                raise ValueError('已有同编号构件或库已满，未覆盖任何内容')
            if png is not None: catalog._validate_png(png)
        else:
            item = items.get(cid)
            if not item or payload.get('revision')!=self.revision(lib,item):
                raise ValueError('构件已改变或删除，请刷新后再确认')
            raw = raws[cid]
            token = uuid.uuid4().hex
            path = self._trash_path(token)
        component = root/'components'/(cid+'.json')
        picture = root/'previews'/(cid+'.png')
        old_index = (root/'catalog.json').read_bytes()
        key = lib+':'+cid
        if not restoring:
            png = catalog._png_bytes(picture) if picture.exists() else None
            backup = catalog._canonical_json({'raw':base64.b64encode(raw).decode(),
                                              'png':base64.b64encode(png).decode() if png else None})
            catalog._atomic_write(path, backup)
            entry = dict(token=token, library=lib, root=str(root), id=cid, name=item['name'],
                         status=item['status'], category=item['category'], deleted=datetime.now().isoformat(timespec='minutes'),
                         digest=hashlib.sha256(backup).hexdigest(), favorite=key in self.data['favorites'])
            records.insert(0,entry)
            self.data['favorites'] = [k for k in self.data['favorites'] if k!=key]
            self.settings['selected'] = [k for k in self.settings['selected'] if k!=key]
            del index[cid]
        else:
            if any(p.exists() or catalog._is_link(p) for p in (component,picture)):
                raise ValueError('同名文件已存在，未覆盖')
            index[cid] = hashlib.sha256(raw).hexdigest()
            records.remove(entry)
            if entry.get('favorite') and key not in self.data['favorites']: self.data['favorites'].append(key)

        changed = []
        try:
            for dest, content in ((component,raw),(picture,png)):
                if content is None: continue
                if restoring:
                    catalog._atomic_write(dest,content)
                else:
                    dest.unlink()
                changed.append((dest,content))
            catalog._write_index(root,index)
            self.save()
        except BaseException:
            for dest, content in reversed(changed):
                if restoring: dest.unlink(missing_ok=True)
                else: catalog._atomic_write(dest,content)
            if (root/'catalog.json').read_bytes()!=old_index:
                catalog._atomic_write(root/'catalog.json',old_index)
            if not restoring: path.unlink(missing_ok=True)
            raise
        if restoring:
            try: path.unlink()
            except OSError: pass  # the original has been restored; never undo a completed restore
        return {'message':('已恢复到原库：' if restoring else '已移入本机回收站：')+item['name']}

    def state(self,p):
        all_items = [(k,i) for k,lib in self.libs.items() for i in lib['items']]
        tokens = str(p.get('query','')).strip().lower().split()
        def match(lib,item):
            if p.get('library') and lib!=p['library']:
                return False
            for field in ('status','category'):
                if p.get(field) and p[field]!=item[field]:
                    return False
            text = ' '.join([lib,item['id'],item['name'],item['category'],item['description'],*item['tags']]).lower()
            return all(t in text for t in tokens) and (not p.get('favorite') or lib+':'+item['id'] in self.data['favorites'])
        hits = [(k,i) for k,i in all_items if match(k,i)]
        start,limit=max(0,int(p.get('offset',0))),max(1,min(int(p.get('limit',24)),48))
        return dict(settings=_view(self.settings),warnings=self.warnings, total=len(hits),
                    presets=[dict(name=e['name'],settings=_view(e['settings'])) for e in self.data['presets']
                             if isinstance(e,dict) and isinstance(e.get('name'),str) and isinstance(e.get('settings'),dict)],
                    trash=[dict(token=e['token'], id=e['id'], library=e['library'], name=e['name'],
                                root=e['root'], status=e.get('status'), category=e.get('category'), deleted=e.get('deleted'),
                                connected=str(self.roots.get(e['library'],''))==e['root']) for e in self.data['trash']],
                    counts=dict(all=len(all_items), **{s:sum(i['status']==s for _,i in all_items) for s in components.STATUSES}),
                    libraries=[dict(id=k,name=v['name'],version=v['version'],root=str(self.roots[k]),
                                    count=len(v['items']),writable=os.access(self.roots[k],os.W_OK),
                                    exportable=sum(_public(i) for i in v['items']),
                                    synced=(self.roots[k]/'.mc-sync.json').exists() or (self.roots[k]/'.git').is_dir())
                               for k,v in self.libs.items()],
                    categories=sorted({i['category'] for _,i in all_items}),
                    items=[self.describe(k,i) for k,i in hits[start:start+limit]])

    def mount(self, path):
        info=catalog.scan(path)
        key=info['id']
        if key=='personal' or key in self.libs and self.roots[key]!=path:
            raise ValueError(f'同名库 {key} 已挂载，请先移除旧挂载（不会删除原文件）')
        self.data['mounts']=list(dict.fromkeys([*self.data['mounts'],str(path)]))
        self.data['ignored']=[m for m in self.data['ignored'] if m!=str(path)]
        self.save()
        return {'library':key, 'message':f"已添加 {info['name']} · {len(info['items'])} 件"}

    def create_library(self, name):
        # A display name is not a filesystem path or a user-supplied library ID.
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
            raise ValueError('请输入 1–40 个字符的库名')
        name = name.strip()
        if any(c in name for c in '/\\:*?"<>|') or name in ('.','..') or not name.isprintable():
            raise ValueError('只填库名，不要填写文件路径或特殊符号')
        if any(lib['name'].casefold()==name.casefold() for lib in self.libs.values()):
            raise ValueError('已有同名库，请换一个名称')
        parent = self.home/'libraries'
        catalog._check_ancestors(parent)
        parent.mkdir(parents=True, exist_ok=True)
        uid = 'local-' + uuid.uuid4().hex[:16]
        if uid in self.libs or (parent/uid).exists(): raise ValueError('库编号冲突，请重试')
        with tempfile.TemporaryDirectory(dir=parent) as work:
            stage = Path(work)/'empty'
            catalog.init(stage, uid, name)
            stage.rename(parent/uid)
            try:
                result = self.mount(parent/uid)
            except BaseException:
                (parent/uid).rename(stage)
                raise
        result['message'] = f'已创建「{name}」，可从构件库复制已审核构件，不会自动上传。'
        return result

    def collect(self, path):
        if path.is_dir():
            packs = [p for p in path.glob('候选构件*.zip') if p.is_file() and not catalog._is_link(p)]
            if not packs: raise ValueError('这里没有候选包。请检查成品目录，或在开启「构件提炼」后完成验收。')
            if len(packs)>1: raise ValueError('目录中有多个候选包，请粘贴要收集的那份 ZIP 的完整路径。')
            path = packs[0]
        if not path.is_file() or path.suffix.lower()!='.zip':
            raise ValueError('请粘贴候选构件 ZIP 的完整路径，不是投影或图片。')
        with tempfile.TemporaryDirectory(dir=self.home) as work:
            source=catalog.import_archive(path,Path(work)/'drafts')
            items=catalog.scan(source)['items']
            if not items or any(i['status'] != 'candidate' for i in items):
                raise ValueError('这里仅收集待审核的项目候选包。整库 ZIP 请到「库管理 → 导入已有构件库」。')
            present=self.libs['personal']['items']
            recipes=[i['recipe'] for i in present]
            used={i['id'] for i in present}
            accepted=[]
            for i in items:
                if i['recipe'] in recipes:
                    continue
                if i['id'] in used:
                    raise ValueError('候选编号已被占用：'+i['id'])
                accepted.append(i)
                recipes.append(i['recipe'])
            for i in accepted:
                png=source/'previews'/(i['id']+'.png')
                catalog.put(self.personal,i,png if png.exists() else None)
            return {'count':len(accepted),'message':f'已收集 {len(accepted)} 件待审核，跳过 {len(items)-len(accepted)} 件重复项'}

    def execute(self,action,p):
        if action=='defaults':
            return {k:v for k,v in _view(self.settings).items() if k!='github'}
        if action=='savePreset':
            name = _preset_name(p.get('name'))
            overwrite = p.get('overwrite',False)
            if type(overwrite) is not bool: raise ValueError('覆盖确认无效')
            preset = dict(name=name, settings=_preset_settings(_settings(p['settings'],extended=True)))
            _validate_saved_tier(preset['settings'])
            presets = self.data['presets']
            found = next((i for i,e in enumerate(presets) if isinstance(e,dict) and e.get('name')==name),None)
            if found is not None and not overwrite: raise ValueError('已有同名方案，请确认覆盖')
            if found is None: presets.append(preset)
            else: presets[found] = preset
            self.save()
            return {'message':('已更新方案：' if found is not None else '已保存方案：')+name+'（仅保存在本机，不会上传）'}
        if action=='deletePreset':
            name = _preset_name(p.get('name'))
            if 'confirmed' in p and p['confirmed'] is not True: raise ValueError('请先确认操作')
            presets = self.data['presets']
            kept = [e for e in presets if not (isinstance(e,dict) and e.get('name')==name)]
            if len(kept)==len(presets): raise ValueError('方案不存在：'+name)
            self.data['presets'] = kept
            self.save()
            return {'message':'已删除方案：'+name}
        if action=='estimate':
            return self._estimate(p['settings'])
        if action not in ('search','info') and not self.personal.exists():
            catalog.init(self.personal,'personal','个人候选库')
        self.discover()
        lib,cid=p.get('library',''),p.get('id','')
        if action=='state': return self.state(p)
        if action=='create': return self.create_library(p.get('name'))
        if action=='search':
            return catalog.search(self.roots.values(),str(p.get('query',''))[:160],data_version=p.get('data_version'),
                                  limit=min(8,int(p.get('limit',5))),category=p.get('category') or None)
        if action=='settings':
            new=_settings(p['settings'])
            _validate_saved_tier(new)
            new['selected'] = self.settings['selected']  # only the use action changes selection
            for key in new['selected']:
                if not _public(self.item(*key.split(':',1))): raise ValueError('仅可选用已验证构件')
            self.settings=new
            self.save()
            return {'message':'设置已保存，下次任务读取'}
        if action in ('import','clone'):
            if action=='import':
                path=_absolute(p['path'])
                if path.is_dir(): return self.mount(path)
                if path.suffix.lower()!='.zip': raise ValueError('请选择库目录或 ZIP')
            dest=self.home/'libraries'/uuid.uuid4().hex
            dest.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                stage=Path(tmp)/'library'
                if action=='clone': repository.clone(p['url'],stage)
                else: catalog.import_archive(path,stage)
                key=catalog.scan(stage)['id']
                if key=='studio.candidates':
                    raise ValueError('这是项目候选包，请到「同步与备份 → 从建筑成品收集新构件」。')
                if key in self.libs or key=='personal': raise ValueError('同名库已挂载，请先移除旧挂载')
                stage.rename(dest)
            return self.mount(dest)
        if action=='collect': return self.collect(_absolute(p['path']))
        if lib not in self.libs: raise ValueError('请选择一个可用的构件库')
        root=self.roots[lib]
        if action=='remote':
            sync=repository._read_sync(root) if lib!='personal' else None
            if not sync: raise ValueError('此库没有关联 GitHub。请使用本地备份。')
            return {'url':sync['url']}
        if action in ('delete','undelete'):
            return self.recycle(lib,cid,p,restoring=action=='undelete')
        if action=='export':
            path=_absolute(p['path'])
            if path.suffix.lower()!='.zip' or path.exists(): raise ValueError('请指定不存在的 .zip 文件路径')
            catalog.export_archive(root,path)
            return {'message':f'已导出已审核构件到 {path}'}
        if action in ('check','pull','publish','history','restore','remove'):
            if lib=='personal': raise ValueError('个人候选库不能移除或直接同步；请先审核并转入独立库')
            if action=='remove':
                self.data['mounts']=[m for m in self.data['mounts'] if m!=str(root)]
                self.data['ignored'].append(str(root))
                self.settings['selected']=[k for k in self.settings['selected'] if not k.startswith(lib+':')]
                self.save()
                return {'message':'已移除挂载，原文件未删除'}
            if action=='history': return repository.history(root)
            if action=='restore': return repository.restore(root,p['revision'])
            return getattr(repository,action)(root,p.get('url') or self.settings['github'])
        key=lib+':'+cid
        if action=='use' and key in self.settings['selected']:
            self.settings['selected'].remove(key)
            self.save()
            return {'message':'已取消选用：'+cid}
        item=self.item(lib,cid)
        if action in ('detail','info'):
            if action=='info' and not _public(item): raise ValueError('仅能查询已审核构件')
            result=self.describe(lib,item,True)
            if action=='info': result.pop('preview')
            return result
        if action in ('favorite','use'):
            values=self.data['favorites'] if action=='favorite' else self.settings['selected']
            if key in values: values.remove(key)
            else:
                if action=='use' and not _public(item): raise ValueError('候选或淘汰构件不能用于正式建造')
                if action=='use' and len(values)>=64: raise ValueError('最多同时选用 64 件')
                values.append(key)
            self.save()
            return {'message':'已更新：'+item['name']}
        if action=='review':
            status=p['status']
            if status in ('verified','featured'): components.build(item)
            catalog.review(root,cid,status)
            if status not in ('verified','featured') and key in self.settings['selected']:
                self.settings['selected'].remove(key);self.save()
            return {'message':'已修改构件状态：'+item['name']}
        if action=='promote':
            if not _public(item) or p['target'] in (lib,'personal'): raise ValueError('请先审核，选择另一个独立库')
            target=self.roots[p['target']]
            if any(i['recipe']==item['recipe'] for i in self.libs[p['target']]['items']):
                raise ValueError('目标库已有相同配方')
            png=root/'previews'/(cid+'.png')
            catalog.put(target,item,png if png.exists() else components.preview(item))
            catalog.review(target,cid,item['status'])
            return {'message':f"已复制到「{self.libs[p['target']]['name']}」，原件保留，未上传。"}
        raise ValueError('未知工坊操作')

    def _estimate(self, raw):
        from studio_team import settings_for_mode
        import studio_tiers as tiers
        extended = _extended(raw)
        settings = _settings(raw, strict_team=not extended)
        modes = ('energy','standard','premium','master','custom') if settings['mode']=='ask' else (settings['mode'],)
        result = []
        for mode in modes:
            if mode=='smart':
                result.append(dict(mode=mode,needsProposal=True))
                continue
            if mode in tiers.TIERS:
                try:
                    cfg=settings_for_mode(explicit_mode=mode,settings=settings)
                except ValueError as exc:
                    result.append(dict(mode=mode,policyError=str(exc),construction=0,
                                       target=1+sum(tiers.TIERS[mode]),variants=0,fuse_role=False,
                                       budgetExceeded=bool(settings.get('tokenBudget') and 'Token' in str(exc))))
                    continue
                result.append({k:cfg[k] for k in ('mode','headcount','team','variants','fuse_role','independent_review',
                              'construction','target','downgraded','batchCount','stageBatches','peak','tokenEstimate','cost','budgetExceeded')})
                continue
            if not extended:
                if mode=='custom' and settings['mode']=='ask' and 1+sum(settings['customTeam'].values())>settings['maxAgents']:
                    result.append(dict(mode=mode,overBudget=True,team=settings['customTeam']))
                    continue
                cfg = settings_for_mode(explicit_mode=mode, settings=settings)
                result.append({k:cfg[k] for k in ('mode','headcount','variants','independent_review','fuse_role','team')})
                continue
            team = normalize_team(settings['customTeam']) if extended and settings['customTeam'] else {}
            if mode=='custom' and team:
                try:management_summary(team,settings)
                except ValueError as error:
                    if 1+sum(team.values())<=settings['projectLimit']:
                        if settings['mode']!='ask' and settings['management']['mode']=='manual':raise
                        result.append(dict(mode='custom',policyError=str(error),team=team))
                        continue
                    result.append(dict(mode='custom',overBudget=True,team=team))
                    continue
            cfg = settings_for_mode(explicit_mode=mode, settings=settings)
            team = normalize_team(cfg['team'])
            if mode=='custom' and 1+sum(team.values())>settings['projectLimit']:
                result.append(dict(mode='custom',overBudget=True,team=team))
                continue
            estimate = management_summary(team, settings) if mode=='custom' else summary(team,{**settings,'projectLimit':8,'autoBatch':True})
            row = {k:cfg[k] for k in ('mode','headcount','variants','independent_review','fuse_role')}
            if mode=='custom':
                row['headcount'] = 1+sum(team.values())+estimate['extraSeats']
                row.update({k:estimate[k] for k in ('extraSeats','fusionPhases','fusionCalls')})
                row['variants'] = max(1,team['designers'])
                row['independent_review'] = any(team[k] for k in ('reviewers','structural','access','artistic'))
                row['fuse_role'] = bool(team['integrators'])
            row['team'] = team
            row.update({k:estimate[k] for k in ('batchCount','stageBatches','peak','tokenEstimate','cost','budgetExceeded')})
            result.append(row)
        return result


class Library:
    """Build-side access; never writes global state, never loads library code."""
    def __init__(self,data_version,*,reuse=None,selected=None,studio=None):
        self.studio=studio or Studio()
        self.version=data_version
        self.reuse=reuse or self.studio.settings['reuse']
        if self.reuse not in OPTIONS['reuse']: raise ValueError('未知复用策略')
        if self.reuse!='original': self.studio.discover()
        self.selected=set(self.studio.settings['selected'] if selected is None else selected)
        self.used=[]

    def place(self,g,key,position,**params):
        if self.reuse=='original' or self.reuse=='specified' and key not in self.selected:
            raise ValueError('本次复用策略不允许该构件')
        item=self.studio.item(*key.split(':',1))
        if not _public(item) or not item['minDataVersion'] <= self.version <= item['maxDataVersion']:
            raise ValueError('未审核或不兼容本次版本')
        result=components.place(g,item,position,**params)
        if not result['ok']: raise ValueError(result['message'])
        self.used.append(dict(key=key,version=item['version'],position=list(position),params=params))
        return result


def main(argv=None):
    ap=argparse.ArgumentParser(description='只读建筑工坊查询，管理操作在侧边栏执行')
    ap.add_argument('action',choices=['defaults','search','info','bridge'])
    ap.add_argument('query',nargs='?',default='')
    ap.add_argument('--category');ap.add_argument('--data-version',type=int);ap.add_argument('--limit',type=int,default=5)
    args=ap.parse_args(argv)
    try:
        if args.action=='bridge':
            request=json.load(sys.stdin)
            result=Studio().execute(request['action'],request['payload'])
        elif args.action=='info':
            lib,cid=args.query.split(':',1)
            result=Studio().execute('info',dict(library=lib,id=cid))
        else:result=Studio().execute(args.action,vars(args))
        print(json.dumps(result,ensure_ascii=False,separators=(',',':')))
        return 0
    except (OSError,KeyError,ValueError,TypeError,RuntimeError) as e:
        print(str(e)[:480],file=sys.stderr);return 1

if __name__=='__main__': sys.exit(main())
