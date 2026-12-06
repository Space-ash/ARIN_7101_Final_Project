"""Independently review the 30 x 300 balanced extension and its grouped analysis.

Reconstructs truth with a separate regex parser, reconstructs window coverage by
suffix packing, and recomputes six-group scores and paired bootstrap intervals.
Imports neither the task generator nor the grouped analysis implementation.
Writes one new receipt outside the two input directories and never overwrites it.

Example:
    python scripts/verify_m4_balanced_extension.py --run RUN_DIRECTORY \\
        --analysis ANALYSIS_DIRECTORY --output NEW_REVIEW.json

This is a technical reproducibility check, not a member acceptance receipt.
"""

import argparse
import gzip, hashlib, json, re
from collections import Counter
from itertools import product
from pathlib import Path
import numpy as np
import pandas as pd

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path, help='Completed balanced run directory')
    parser.add_argument('--analysis', required=True, type=Path, help='Grouped analysis directory')
    parser.add_argument('--output', required=True, type=Path, help='New independent review JSON path')
    args=parser.parse_args(argv)
    run=args.run.resolve()
    analysis=args.analysis.resolve()
    destination=args.output.resolve()
    if any(destination==root or root in destination.parents for root in (run,analysis)):
        raise ValueError('Independent receipt must be outside both frozen input directories')
    if destination.exists(): raise FileExistsError(destination)
    sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    manifest=json.loads((run/'manifest.json').read_bytes())
    receipt=json.loads((analysis/'audit/verification.json').read_bytes())
    for folder,record in [(run,manifest),(analysis,receipt)]:
        for name,expected in record['files'].items():
            assert sha(folder/name)==expected, name
    plan=json.loads((run/'config/plan.json').read_bytes())
    cfg=manifest['config']
    with gzip.open(run/'data/dialogues.jsonl.gz','rt',encoding='utf8') as f:
        episodes=[json.loads(line) for line in f]
    out=pd.read_csv(run/'tables/outcomes.csv.gz',float_precision='round_trip')
    replay=pd.read_csv(run/'tables/replay.csv.gz',float_precision='round_trip')
    K=['scenario','seed','t']
    assert len(episodes)==30 and len(out)==36000 and len(replay)==36000
    assert not out.duplicated(K+['arm']).any()
    assert not replay.duplicated(K+['method','alg_seed']).any()
    assert sorted(ep['seed'] for ep in episodes)==plan['dialogue_seeds']
    assert set(replay['method'])=={'LaplaceCTS','RuleRouter'}
    assert sorted(replay.alg_seed.unique())==plan['algorithm_seeds']
    assert out.groupby(K).size().eq(4).all()
    assert replay.groupby(K).size().eq(4).all()
    aliases={'dataset':'dataset','data source':'dataset','language':'language','coding language':'language','metric':'metric','evaluation measure':'metric','deadline':'deadline','due date':'deadline'}
    pat='|'.join(re.escape(s) for s in sorted(aliases,key=len,reverse=True))
    factre=re.compile(r'^For project (P\d+): the ('+pat+r') is (V\d+)\.')
    focusre=re.compile(r'^Focus is project (P\d+)\.')
    unitre=re.compile(r'\w+|[^\w\s]')
    features=[]
    for ep in episodes:
        h=ep['history']
        assert [m['id'] for m in h]==list(range(len(h)))
        assert [p['t'] for p in ep['probes']]==list(range(300))
        counts=[len(unitre.findall(m['text'])) for m in h]
        seen=0; facts={}; versions={}; focus=None
        def suffix_ids(end,limit,budget):
            selected=[]; used=0
            for pos in range(end-1,max(-1,end-limit-1),-1):
                if used+counts[pos]>budget: break
                used+=counts[pos];selected.append(pos)
            return selected
        for p in ep['probes']:
            while seen<p['end']:
                text=h[seen]['text']
                m=focusre.match(text)
                if m: focus=m[1]
                m=factre.match(text)
                if m:
                    key=(m[1],aliases[m[2]])
                    history=versions.setdefault(key,[])
                    if not history or history[-1]!=m[3]: history.append(m[3])
                    facts[key]=(m[3],seen)
                seen+=1
            ids=re.findall(r'\bP\d+\b',p['question'])
            pronoun=bool(re.search(r'\bits\b',p['question'],re.I))
            assert bool(ids)!=pronoun
            cue='pronoun' if pronoun else 'explicit'
            owner=focus if pronoun else ids[0]
            attr=next(aliases[name] for name in sorted(aliases,key=len,reverse=True)
                      if re.search(r'\b'+re.escape(name)+r'\b',p['question']))
            gold,evidence=facts[(owner,attr)]
            old=versions[(owner,attr)][:-1]
            assert p['gold']==gold and p['evidence']==evidence and p['old_values']==old
            assert owner==focus and p['qtype']=='recent'
            short=int(evidence in suffix_ids(p['end'],3,128))
            long=int(evidence in suffix_ids(p['end'],p['end'],512))
            window='short' if short else 'long_only' if long else 'beyond_long'
            conflict='updated' if old else 'none'
            assert p['window']==window and p['cue']==cue and p['conflict']==conflict
            assert p['short_covered']==short and p['long_covered']==long
            assert p['block']==p['t']//60+1 and p['age']==p['end']-evidence
            features.append(dict(scenario=ep['scenario'],seed=ep['seed'],t=p['t'],
                                 window=window,cue=cue,conflict=conflict,block=p['block'],
                                 age=p['age'],short=short,long=long))
    q=pd.DataFrame(features)
    assert len(q)==9000
    cells=q.groupby(['seed','block','window','cue','conflict']).size()
    assert len(cells)==1800 and cells.eq(5).all()
    whole=q.groupby(['seed','window','cue','conflict']).size()
    assert len(whole)==360 and whole.eq(25).all()
    group_support=q.groupby(['seed','window','cue']).size()
    assert len(group_support)==180 and group_support.eq(50).all()
    ref=out.pivot(index=K,columns='arm',values='coverage').reset_index().merge(q,on=K,validate='one_to_one')
    assert ref.recent_short.eq(ref.short).all() and ref.recent_long.eq(ref.long).all()
    joined=replay.merge(out[K+['arm','y','cost','utility','coverage','outdated']],
                        on=K+['arm'],validate='many_to_one',suffixes=('','_source'))
    for c in ['y','cost','utility','coverage','outdated']:
        np.testing.assert_allclose(joined[c],joined[c+'_source'],rtol=0,atol=1e-12)
    np.testing.assert_allclose(out.utility,out.y-cfg['lambda']*out.cost/cfg['cost_reference'],rtol=0,atol=1e-12)
    overlap=[c for c in q.columns if c not in K and c in replay.columns]
    r=replay.drop(columns=overlap).merge(q,on=K,validate='many_to_one')
    rr=r[r.method.eq('RuleRouter')]
    assert rr.arm.eq(np.where(rr.cue.eq('pronoun'),'recent_short','resolved_tfidf')).all()
    methods=['LaplaceCTS','RuleRouter']
    windows=['short','long_only','beyond_long']
    cues=['pronoun','explicit']
    seeds=sorted(q.seed.unique())
    labels=list(product(windows,cues))
    g=(r.groupby(['seed','method','alg_seed','window','cue'])[['y','cost','utility']].mean()
         .groupby(['seed','method','window','cue']).mean())
    overall=(r.groupby(['seed','method','alg_seed'])[['y','cost','utility']].mean()
              .groupby(['seed','method']).mean())
    cube=np.array([[[g.loc[(s,m,w,c),'y'] for w,c in labels] for m in methods] for s in seeds])
    a=np.array([[overall.loc[(s,m),'y'] for m in methods] for s in seeds])
    u=np.array([[overall.loc[(s,m),'utility'] for m in methods] for s in seeds])
    c=np.array([[overall.loc[(s,m),'cost'] for m in methods] for s in seeds])
    def hmean(x):
        x=np.asarray(x)
        positive=(x>0).all(axis=-1)
        inv=np.divide(1,x,out=np.zeros_like(x,dtype=float),where=x>0)
        return np.divide(x.shape[-1],inv.sum(axis=-1),out=np.zeros_like(inv.sum(axis=-1)),where=positive)
    G=cube.mean(axis=0)
    point=np.column_stack([a.mean(axis=0),hmean(G),G.min(axis=-1),u.mean(axis=0)])
    indices=np.random.default_rng(receipt['bootstrap']['seed']).integers(0,30,size=(receipt['bootstrap']['resamples'],30))
    bg=cube[indices].mean(axis=1)
    draws=np.stack([a[indices].mean(axis=1),hmean(bg),bg.min(axis=-1),u[indices].mean(axis=1)],axis=-1)
    metrics=['accuracy','harmonic_accuracy','worst_group_accuracy','net_utility']
    summary=pd.read_csv(analysis/'tables/summary.csv',float_precision='round_trip').query("partition == 'window_cue6'").set_index('method')
    groups=pd.read_csv(analysis/'tables/groups.csv',float_precision='round_trip').query("partition == 'window_cue6'").set_index(['method','group'])
    contrast=pd.read_csv(analysis/'tables/contrasts.csv',float_precision='round_trip').query("partition == 'window_cue6'").set_index('metric')
    errors=[]
    bounds=np.quantile(draws,[.025,.975],axis=0)
    contrastbounds=np.quantile(draws[:,0]-draws[:,1],[.025,.975],axis=0)
    for mi,m in enumerate(methods):
        for j,metric in enumerate(metrics):
            errors.extend([abs(summary.loc[m,metric]-point[mi,j]),
                           abs(summary.loc[m,metric+'_low_95']-bounds[0,mi,j]),
                           abs(summary.loc[m,metric+'_high_95']-bounds[1,mi,j])])
        for gi,(w,cue) in enumerate(labels):
            errors.append(abs(groups.loc[(m,w+'|'+cue),'accuracy']-G[mi,gi]))
    for j,metric in enumerate(metrics):
        errors.extend([abs(contrast.loc[metric,'difference']-(point[0,j]-point[1,j])),
                       abs(contrast.loc[metric,'low_95']-contrastbounds[0,j]),
                       abs(contrast.loc[metric,'high_95']-contrastbounds[1,j])])
    assert max(errors)<1e-12,max(errors)
    oracle=out.groupby(K).y.max().rename('answerable').reset_index()
    q=q.merge(oracle,on=K,validate='one_to_one')
    ability=q.groupby(['window','cue']).agg(questions=('t','size'),answerable=('answerable','sum'),
                                           answerability=('answerable','mean')).reset_index()
    ages=q.groupby('window').age.agg(['min','max']).reset_index()
    choices=(r.groupby(['method','arm']).size().rename('count').reset_index())
    choices['share']=choices['count']/choices.groupby('method')['count'].transform('sum')
    block=(r.groupby(['seed','method','alg_seed','block'])[['y','utility','cost']].mean()
             .groupby(['seed','method','block']).mean().groupby(['method','block']).mean().reset_index())
    cellaccuracy=(r.groupby(['seed','method','alg_seed','window','cue','conflict']).y.mean()
                   .groupby(['seed','method','window','cue','conflict']).mean()
                   .groupby(['method','window','cue','conflict']).mean().rename('accuracy').reset_index())
    report=dict(
        passed=True,scope='Independent offline technical review of new balanced extension; not member acceptance',
        implementation='No import of m4_grouped_metrics or m4_balanced_task; independent regex truth parser, suffix reconstruction and pandas/numpy aggregation',
        verifier_code_sha256=sha(Path(__file__)),
        source_manifest_sha256=sha(run/'manifest.json'),
        analysis_receipt_sha256=sha(analysis/'audit/verification.json'),
        source_files={name:sha(run/name) for name in ['data/dialogues.jsonl.gz','tables/outcomes.csv.gz','tables/replay.csv.gz']},
        checks=dict(dialogues=len(episodes),questions=len(q),four_arm_rows=len(out),replay_rows=len(replay),
                    independently_reconstructed_truth_questions=len(q),independently_reconstructed_window_questions=len(q),
                    per_block_cells=len(cells),questions_per_block_cell=5,questions_per_dialogue_primary_group=50,
                    source_and_analysis_manifest_hashes='all matched',
                    bootstrap_draws=len(indices),bootstrap_unit='paired complete dialogue',
                    max_abs_metric_and_interval_error=max(errors),new_api_calls=0),
        primary_metrics=[dict(method=m,**{metric:float(point[i,j]) for j,metric in enumerate(metrics)},
                              mean_cost=float(c[:,i].mean()),
                              weakest_groups=[w+'|'+cue for k,(w,cue) in enumerate(labels) if abs(G[i,k]-G[i].min())<1e-12])
                         for i,m in enumerate(methods)],
        primary_group_accuracies=[dict(method=m,group=w+'|'+cue,accuracy=float(G[i,j]))
                                 for i,m in enumerate(methods) for j,(w,cue) in enumerate(labels)],
        primary_contrasts=[dict(metric=metric,difference=float(point[0,j]-point[1,j]),
                                low_95=float(contrastbounds[0,j]),high_95=float(contrastbounds[1,j]))
                           for j,metric in enumerate(metrics)],
        four_arm_answerability_by_group=ability.to_dict('records'),
        evidence_ages=ages.to_dict('records'),arm_shares=choices.to_dict('records'),
        block_trends=block.to_dict('records'),twelve_cell_accuracies=cellaccuracy.to_dict('records'),
        interpretation_notes=[
            'Group membership is shared across policies and derived from evidence placement, cue text and public prior versions, never from correctness.',
            'Equal-window quotas make the short-covered share one third, while RuleRouter still chooses the short arm for all pronoun queries (one half).',
            'A zero observed group makes harmonic and weakest-group scores zero; a degenerate empirical interval is not a population-zero claim.',
            'This synthetic frozen-policy comparison does not establish general superiority or causal attribution to one changed generator factor.',
            'The harmonic score is correctness-based, not the archived cost-sensitive net utility; both remain reported.',
            'Independent technical reconstruction does not replace M3/M5 acceptance.'
        ])
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open('x',encoding='utf8') as f: json.dump(report,f,indent=2,ensure_ascii=False);f.write('\n')
    print(json.dumps({k:report[k] for k in ['passed','checks','primary_metrics','primary_contrasts','four_arm_answerability_by_group','evidence_ages','arm_shares','block_trends']},indent=2))
    print('Saved',destination)


if __name__ == '__main__':
    main()

