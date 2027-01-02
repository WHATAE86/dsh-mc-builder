"""Data-only construction boxes. Never expand a large fill into Python block rows."""
import math
import numpy as np
from mcgen import Grid
from mcgen.grid import parse_state


def place(grid, boxes, *, remaining):
    """Validate and apply inclusive axis-aligned additions. Different materials never overwrite."""
    if not isinstance(boxes, list) or len(boxes)>100_000:
        raise ValueError('fills 须为不超过十万项的列表')
    added = 0
    for row in boxes:
        if not isinstance(row,list) or len(row)!=7:
            raise ValueError('fills 每项为 [x0,x1,y0,y1,z0,z1,state]')
        x,a,y,b,z,c,state = row
        if (any(type(i) is not int for i in row[:6]) or not
                (0<=x<=a<grid.X and 0<=y<=b<grid.Y and 0<=z<=c<grid.Z)):
            raise ValueError('fills 坐标越界或次序错误')
        if (not isinstance(state,str) or not state.strip() or len(state)>512 or '\n' in state or
                parse_state(state)[0].split(':')[-1] in ('air','cave_air','void_air')):
            raise ValueError('区域施工必须为非空气方块')
        remaining -= (a-x+1)*(b-y+1)*(c-z+1)
        if remaining<0:
            raise ValueError('施工区域重复体积过大，请合并重复范围')
        block = grid.state_id(state)
        view = grid.blocks[y:b+1,x:a+1,z:c+1]
        if np.any((view!=0)&(view!=block)):
            raise ValueError(f'施工范围与已有方块冲突：{row[:6]}')
        added += view.size - int(np.count_nonzero(view))
        view.fill(block)
    return added,remaining


def assemble(out, plan, fusion, *, require_all):
    import studio_team as team
    import studio_zones as zones
    size = team.check_volume(plan['size'])
    site = out/'总体规划.json'
    # A scale model is a reference, not the base layer of a full-size project.
    reference = site.is_file() and team._load(site).get('draftOnly') is True
    base = [] if reference else fusion.get('blocks',[])
    grid = team.grid_from_design(dict(size=list(size),schema=team.SCHEMA_FUSION,blocks=base))
    remaining = 3*math.prod(size)
    boxes, points, contributions = [],list(base),[]
    total = len(base)
    for worker in plan['builders']:
        path=out/worker['owned_files'][0]
        if not path.is_file() and not require_all:continue
        if path.is_symlink() or not path.resolve().is_relative_to(out.resolve()) or path.stat().st_size>48*1024*1024:
            raise ValueError('施工数据不是项目内的有效文件')
        data=team._load(path)
        if not isinstance(data,dict) or data.get('role')!=worker['role'] or not isinstance(data.get('notes'),str):
            raise ValueError('施工成员或说明与清单不符')
        rows=data.get('blocks',[]); fills=data.get('fills',[])
        if not isinstance(rows,list) or not isinstance(fills,list) or not (rows or fills):
            raise ValueError('施工需要非空 blocks 或 fills')
        if len(rows)+len(points)>team.MAX_FUSED_BLOCKS or len(fills)+len(boxes)>100_000:
            raise ValueError('明细超限，请将规则区域压缩成不重复的 fills')
        seen=set(); added=0
        for row in rows:
            if not isinstance(row,list) or len(row)!=4:raise ValueError('施工明细应为 [x,y,z,state]')
            x,y,z,state=row
            if any(type(i) is not int for i in row[:3]) or not grid.in_bounds(x,y,z):raise ValueError('施工坐标越界')
            if (x,y,z) in seen:raise ValueError('施工明细存在重复坐标')
            seen.add((x,y,z))
            if not isinstance(state,str) or not state.strip() or '\n' in state or parse_state(state)[0].split(':')[-1] in ('air','cave_air','void_air'):
                raise ValueError('施工明细含无效状态')
            current=int(grid.blocks[y,x,z]); target=grid.state_id(state)
            if current and current!=target:raise ValueError(f'施工冲突：{x,y,z}')
            if not current:
                points.append(row);grid.blocks[y,x,z]=target;added+=1
        count,remaining=place(grid,fills,remaining=remaining)
        problems=zones.validate_build(out,plan,worker,rows) if rows else []
        if fills:problems.extend(zones.validate_fills(out,plan,worker,fills))
        if problems:raise ValueError('; '.join(problems[:3]))
        boxes.extend(fills);total+=added+count
        contributions.append(dict(role=worker['role'],added=added+count,notes=data['notes'][:400]))
    if require_all and not total:raise ValueError('全尺寸施工不得为空')
    return dict(fusion,blocks=points,fills=boxes,contributions=contributions,placed=total,
                site_sha256=team._sha256(site) if site.is_file() else None)
