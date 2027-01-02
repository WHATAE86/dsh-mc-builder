"""Translate the lead's design goal into a project-local rendering budget."""
import re


def choose(brief, size, cfg, *, focus='auto', action='first', count=None, previous=None):
    """Return a concrete level; it never changes the final grid, team or authorizations."""
    x,y,z=size
    candidates=cfg['drafts'] if count is None else count
    large=x*z>=16384 or x*y*z>=1_000_000
    tiny=x*y*z<=15000
    cap=cfg.get('tokenBudget',0)
    constrained=bool(cap and cfg.get('tokenEstimate',0)*5>=cap*4)
    fast=cfg.get('modelPolicy') in ('speed','economy')
    if action=='refine':
        # Spend detail on finalists rather than all alternatives. Never downgrade
        # a previous fine study simply because the remaining budget is tight.
        if previous=='high' or (previous=='fine' and large and not (fast or constrained)):
            return 'high'
        if previous=='fine' or (large and candidates==1 and not constrained):return 'fine'
        return 'standard' if previous=='quick' else 'fine'
    if tiny or focus=='massing':return 'quick'
    if focus=='detail' and not constrained:
        return 'fine' if large and candidates<=2 else 'standard'
    if focus=='layout':return 'standard'
    if (fast or constrained or candidates>=3 or action in ('add','redo') or
            re.search(r'快速草图|只看轮廓|只看布局|概念比选|quick sketch',brief,re.I)):
        return 'quick'
    if large and candidates==1 and (cfg.get('modelPolicy')=='quality' or
            re.search(r'精细内饰|复杂地形|高精度|精细立面|detailed interior',brief,re.I)):
        return 'fine'
    return 'standard'
