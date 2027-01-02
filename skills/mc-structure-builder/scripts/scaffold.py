"""Create a compact design-only project. No invented DataVersion or self-scores."""
import argparse
from pathlib import Path
import re
import sys


def parse_size(text):
    try:
        size = tuple(int(v) for v in re.split('[,xX×]', text))
    except ValueError as exc:
        raise argparse.ArgumentTypeError('size: X,Y,Z') from exc
    if len(size) != 3 or min(size) < 1:
        raise argparse.ArgumentTypeError('size: X,Y,Z positive integers')
    return size


def safe_file_stem(name):
    return re.sub(r'[\\/:*?"<>|\s]+', '_', name.strip()).strip('._') or '我的建筑'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project_dir',type=Path)
    ap.add_argument('--name', default='我的建筑')
    ap.add_argument('--size',required=True,type=parse_size)
    ap.add_argument('--data-version',required=True,type=int)
    ap.add_argument('--no-interior',action='store_true')
    ap.add_argument('--force',action='store_true')
    args = ap.parse_args(argv)
    if args.data_version < 1:
        ap.error('请核对本次目标 DataVersion')
    dest = args.project_dir.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    build = dest/'build.py'
    if build.exists() and not args.force:
        ap.error('build.py 已存在，未覆盖')
    name = safe_file_stem(args.name)
    build.write_text(f'''from pathlib import Path
import sys
sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})
from mcgen import Grid, shapes, curves, atelier
from studio import Library
import deliver

SIZE = {args.size!r}

def build():
    g = Grid(*SIZE)
    library = Library({args.data_version})  # 可传 reuse 和 selected 覆盖本项目选项
    # library.place(g, 'meridian:stairs.open', (x,y,z), steps=6)；检查覆盖数和楼板开口
    # 按总体规划分区施工，主轴与接口共用坐标；有已装配团队成果时用 studio_run.build_from 载入。
    # 直通迎宾段登记 plan['entry_axes']；完整园林逐区登记 plan['garden_zones']。字段见 references/quick.md。
    # 只在用户允许区域建造。用 shapes.staircase，宽拱用 grand_entrance。不要照抄示例坐标。
    # box 和 portals 均为闭区间 [x0,x1,y0,y1,z0,z1]；脚点是站立空气格，不是地板。
    plan = dict(brief='', ground_y=0, buildings=[],  # 原提示词和确认条件；每栋填 dict(name=...,box=[...],footprint_y=[低,高])
                roofs=[],  # 屋面专用完整状态名列表；不要混用做墙或家具
                seeds=[], targets=[], portals=[],  # 一个室外脚点、各层各厅脚点、入口净空盒
                views=[],  # 三个 [眼睛xyz,目标xyz]：入口、室内/楼梯、全景
                used_components=library.used, candidates=[],
                origin='原创设计；未联网', revision='')  # 看草稿后记实际改进
    return g, plan

if __name__ == '__main__':
    sys.exit(deliver.main(build, {name!r}, {args.data_version}, Path(__file__).parent/'out', interior={not args.no_interior}))
''', encoding='utf-8')
    readme = dest/'README.md'
    if not readme.exists():
        readme.write_text(f'# {name} · {args.size} · DataVersion {args.data_version}\n\n'
                          '填写 build.py 的 build()，运行 python build.py --draft 看总览，再 python build.py 正式复核。'
                          '可加 --split。保留 out 中的完整版，分区按清单偏移放置。离线验证不等于游戏实测。\n'
                          '工程通过后按工坊 project.md 做总图核对、玩家巡检与五类复核，不能以工程通过代替最终验收。\n',encoding='utf-8')
    print('编辑',build,'→ python build.py --draft → python build.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
