"""Generate the static preview using only Python's standard library."""
from datetime import date
from hashlib import sha256
from html import escape as h
import json
from functools import lru_cache
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import quote, urlencode, urlparse

from checks import check_files, check_task, normalize_scores, require_text

ROOT = Path(__file__).resolve().parent
CSS_VERSION = sha256((ROOT / 'assets/site.css').read_bytes()).hexdigest()[:12]
CONTENT = ROOT / 'content'
SITE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'site'
REPO = 'https://github.com/postposttrainbench/postposttrainbench.github.io'
PILOT = 'games/checkers'
TEMPLATES = ROOT / 'templates'
BRANCH = 'main'
CONTRIBUTE = {'task':'Propose a task', 'solution':'Submit a solution', 'research':'Submit research'}
ARROW = '<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 13 13 3M3 3h10v10" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>'
LOGO = '<svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M0 0h16v16H0zM16 16h16v16H16z"/><circle fill="#e04926" cx="24" cy="8" r="7"/></svg>'
LOCK = '<svg viewBox="0 0 16 16" aria-hidden="true"><g stroke="currentColor" fill="none" stroke-width="1.5" stroke-linecap="round"><path d="M4.75 7V5a3.25 3.25 0 0 1 6.5 0v2"/><rect x="2.75" y="7" width="10.5" height="7.5" rx="1.7"/><path d="M8 10v1.5"/></g></svg>'
TASKS, POSTS = {}, []

def read(p):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        raise ValueError(f'{p}: {exc}') from exc

def slug(v):
    if not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*',v):
        raise ValueError(f'Use a lowercase, hyphenated filename or directory: {v}')
    return v

def link(url, label, cls=''):
    if not url:
        return h(label)
    parsed = urlparse(url)
    if parsed.scheme != 'https' or not parsed.hostname:
        raise ValueError(f'Expected an HTTPS link: {url}')
    return f'<a class="{cls}" href="{h(url)}">{h(label)}</a>'

def task_url(t):
    return f'~/tasks/{t["key"]}/'

def research_url(task=None):
    return f'~/research/{task["research_slug"]}/' if task else '~/research/'

def article_url(post):
    return f'~/research/{post["id"]}/'

def solution_url(t,s):
    return f'~/tasks/{t["key"]}/solutions/{s["id"]}.html'

def read_content():
    check_files(ROOT)
    research_paths = {}
    for path in sorted((CONTENT/'tasks').glob('*/*/task.json')):
        t = read(path)
        check_task(t, path)
        key = '/'.join(map(slug,path.relative_to(CONTENT/'tasks').parts[:-1]))
        t['key'] = key
        route = slug(t.get('research_slug', path.parent.name))
        if route in research_paths:
            raise ValueError(f'{path}: /research/{route}/ already belongs to {research_paths[route]}. Set a unique research_slug.')
        t['research_slug'] = route
        research_paths[route] = key
        if t.get('reference'):
            require_text(t['reference'], 'name', path)
            normalize_scores(t, t['reference'], path)
            if 'result' not in t['reference']:
                raise ValueError(f'{path}: reference needs a result')
        t['solutions'] = []
        for f in sorted((path.parent/'solutions').glob('*.json')):
            s = read(f)
            require_text(s, 'name author method', f)
            s['id'] = slug(f.stem)
            if s.get('task_version', t['version']) != t['version']:
                raise ValueError(f'{f}: task_version must match {key} v{t["version"]}')
            normalize_scores(t, s, f)
            t['solutions'].append(s)
        t['solutions'].sort(key=lambda s:(s.get('order',999),s['name']))
        TASKS[key] = t
    for path in sorted((CONTENT/'research').glob('*.md')):
        try:
            start, meta, body = path.read_text(encoding='utf-8').split('---\n', 2)
            p = dict(line.split(': ', 1) for line in meta.strip().splitlines() if line.strip())
            if start or not body.strip():
                raise ValueError
        except ValueError as exc:
            raise ValueError(f'{path}: provide article metadata between --- lines and a body') from exc
        require_text(p, 'title author date type summary', path)
        p['id'] = slug(path.stem)
        if p['id'] in research_paths:
            raise ValueError(f'{path}: article path conflicts with a task filter. Choose another filename.')
        p['tasks'] = list(dict.fromkeys(key.strip() for key in p.get('tasks','').split(',') if key.strip()))
        for key in p['tasks']:
            if key not in TASKS: raise ValueError(f'Unknown task {key} in {path}')
        p['solutions'] = []
        for ref in p.get('references','').split(','):
            if not ref.strip(): continue
            key,solution_id = ref.strip().rsplit('/',1)
            if key not in p['tasks']: raise ValueError(f'Include {key} among the related tasks')
            t = TASKS[key]
            solution = next((s for s in t['solutions'] if s['id']==solution_id),None)
            if solution is None: raise ValueError(f'Unknown solution {ref}')
            p['solutions'].append((t,solution))
        try:
            p['date'] = date.fromisoformat(p['date'])
        except ValueError as exc:
            raise ValueError(f'{path}: use YYYY-MM-DD for the article date') from exc
        p['body'] = body
        POSTS.append(p)
    POSTS.sort(key=lambda post:post['date'], reverse=True)
    for task in TASKS.values():
        task['posts'] = [post for post in POSTS if task['key'] in post['tasks']]

def starter(kind, task=None):
    """Return a real content path and the editable file to propose in a PR."""
    if kind == 'research':
        text = (TEMPLATES/'research.md').read_text(encoding='utf-8')
        text = text.replace('YYYY-MM-DD', date.today().isoformat())
        if task:
            text = text.replace('tasks: games/checkers', 'tasks: '+task['key'])
        else:
            text = text.replace('tasks: games/checkers\n', '')
        return 'content/research/my-article.md', text
    if kind == 'task':
        data = read(TEMPLATES/'task.json')
        category = task or TASKS[PILOT]
        data['category'] = category['category']
        folder = category['key'].split('/')[0]
        path = f'content/tasks/{folder}/my-task/task.json'
    elif kind == 'solution':
        task = task or TASKS[PILOT]
        data = read(TEMPLATES/'solution.json')
        data['task_version'] = task['version']
        data['result'] = dict.fromkeys(task['metrics'])
        data['retained'] = dict.fromkeys(task['retention_metrics'])
        path = f'content/tasks/{task["key"]}/solutions/my-solution.json'
    else:
        raise ValueError(f'Unknown contribution type {kind}')
    return path, json.dumps(data, ensure_ascii=False, indent=2)+'\n'

@lru_cache(maxsize=None)
def editor_url(kind, task_key):
    path, text = starter(kind, TASKS.get(task_key))
    query = urlencode({'filename':path, 'value':text}, quote_via=quote, safe='/')
    return f'{REPO}/new/{BRANCH}?{query}'

def contribution_link(kind, task=None, *, menu=False):
    label = CONTRIBUTE[kind]
    plus = '' if menu else '<span aria-hidden="true">+</span> '
    style = '' if menu else ' class="pluslink"'
    if kind == 'solution' and not task and len(TASKS) > 1:
        return f'<a{style} href="~/#tasks" title="Choose a task to submit a solution">{plus}{label} →</a>'
    url = editor_url(kind,task['key'] if task else None)
    return (f'<a{style} href="{h(url)}" target="_blank" rel="noopener noreferrer" '
            f'aria-label="{label} in the GitHub file editor (opens in a new tab)">{plus}{label} {ARROW}</a>')

def page(path, title, active, body, description='Can a frontier model teach an open model a new skill while preserving its existing capabilities?', *, task=None):
    if path.endswith('/'):
        path += 'index.html'
    path = Path(path)
    prefix = '../' * (len(path.parts)-1) or './'
    def nav(text, url):
        here = ' aria-current="page"' if text == active else ''
        return f'<a class="series-item"{here} href="~/{url}">{text}</a>'
    menu = ''.join(contribution_link(kind, task, menu=True) for kind in CONTRIBUTE)
    doc = f'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{h(title)} · PostPostTrainBench</title>
<meta name="description" content="{h(description)}">
<link rel="icon" href="~/assets/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="~/assets/site.css?v={CSS_VERSION}">
<script defer src="~/assets/site.js"></script>
</head>
<body id="top">
<a class="skip" href="#main">Skip to content</a>
<header>
  <a class="brand" href="~/">{LOGO}<span>PostPostTrainBench</span></a>
  <nav class="series" aria-label="Main">{nav("Tasks","")}{nav("Research","research/")}{nav("About","about/")}</nav>
  <div class="actions">
    <details class="contribute"><summary><span aria-hidden="true">+</span> Contribute <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true"><path stroke="currentColor" stroke-width="1.6" fill="none" d="m2 5 5 5 5-5"/></svg></summary>
    <div class="menu"><div class="eyebrow">GitHub pull requests</div>{menu}<p>Rename the file or folder, fill in the template and propose a change.</p></div></details>
    <a class="link git" href="{REPO}">GitHub {ARROW}</a>
  </div>
</header>
<main id="main">{body}</main>
<footer><span>PostPostTrainBench</span><a class="link footgit" href="{REPO}">GitHub {ARROW}</a><a href="#top">Back to top ↑</a></footer>
</body></html>'''
    dest = SITE / path
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(doc.replace('href="~/','href="'+prefix).replace('src="~/','src="'+prefix),encoding='utf-8')

def redirect(path, target):
    """Keep existing bookmarks working on a static host, including their fragments."""
    dest = SITE / path
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>PostPostTrainBench</title>
<link rel="canonical" href="{h(target)}">
<script>location.replace({json.dumps(target)} + location.search + location.hash)</script>
<noscript><meta http-equiv="refresh" content="0;url={h(target)}"></noscript>
</head><body><a href="{h(target)}">Continue to PostPostTrainBench</a></body></html>''', encoding='utf-8')

def headline(question):
    lines=[]
    for line in question.splitlines():
        bits = h(line).split('*')
        lines.append(''.join(f'<em>{s}</em>' if i%2 else s for i,s in enumerate(bits)))
    return '<br>'.join(lines)

def illustration(t):
    if 'image' not in t:
        return ''
    file = t['image']
    if not re.fullmatch(r'[a-z0-9-]+\.(svg|png|jpg|webp)',file) or not (ROOT/'assets'/file).is_file():
        raise ValueError('Provide a local illustration in assets')
    return f'<img class="board" src="~/assets/{file}" width="680" height="470" alt="{h(t["alt"])}">'

def version(t):
    return f'<span class="version">v{h(t["version"])}</span>'

def intro(kicker,title,text,kind=None,task=None):
    plus = contribution_link(kind,task) if kind else ''
    return f'<section class="intro"><div class="kicker">{kicker}</div><h1>{title}</h1><div class="split"><p>{text}</p>{plus}</div></section>'

def catalogue():
    body = '''<section class="intro catalog-intro">
      <h1>Teaching <span class="marked">open<svg width="0" height="0" viewBox="0 0 160 14" preserveAspectRatio="none" aria-hidden="true">
        <path d="M1 10.1C32 3.9 98 -1.7 153 3.9Q162 5.2 157.5 7.3C118 4.1 48 7 3.5 13.5Q-1 13 1 10.1Z"/>
      </svg></span> models <em class="nobreak">new skills</em></h1>
      <p>Open-source software gives us the freedom to use, modify and improve it. Open-weight models offer a similar freedom, but how practical is it to teach them something new?</p>
      <p>We're collecting tasks, training recipes and experiments to find out.</p>
    </section>
    <section id="tasks" aria-label="Tasks">
      <div class="filter-bar">
        <nav class="categories" aria-label="Task categories">'''
    groups = {}
    for t in TASKS.values():
        groups.setdefault(t['key'].split('/')[0],[]).append(t)
    keys = {key:group[0]['category'] for key,group in groups.items()}
    for i,(key,c) in enumerate(keys.items()):
        selected = ' aria-current="location"' if i == 0 else ''
        body += f'<a class="series-item" href="#{key}"{selected}>{h(c)}</a>'
    for i in range(len(groups)+1,4):
        body += f'<span class="series-item locked" title="Coming soon" aria-label="Upcoming category">{LOCK}<span class="concealed" aria-hidden="true">Series 0{i}</span></span>'
    body += '</nav>' + contribution_link('task') + '</div>'
    for key,c in keys.items():
        body += f'<section class="tasklist" id="{key}" aria-label="{h(c)}">'
        for t in groups[key]:
            solutions = len(t['solutions'])
            articles = len(t['posts'])
            body += f'''<article class="task-row"><div>
              <span class="eyebrow">{h(c)} &nbsp; / &nbsp; {h(t['budget'])}</span>
              <h2><a class="task-link" href="{task_url(t)}">{h(t['name'])}</a> {version(t)}</h2><p>{h(t['summary'])}</p>
              <div class="task-links">
                <a href="{task_url(t)}#leaderboard">Leaderboard</a>
                <a href="{task_url(t)}#solutions">{solutions} solution{'' if solutions==1 else 's'}</a>
                <a href="{research_url(t)}">{articles} article{'' if articles==1 else 's'}</a>
              </div>
            </div>{illustration(t)}</article>'''
        body+='</section>'
    body+='<div class="between"><span>More categories coming soon</span></div></section>'
    page('index.html','Tasks','Tasks',body)
    redirect('tasks/index.html','../')

def retention(v):
    if not v: return '—'
    return ' <span>/</span> '.join(f'{float(n):g}%' for n in v)

def leaderboard(t):
    metrics = t['metrics']
    retention_labels = h(' / '.join(t['retention_metrics']))
    labels = {'W':'Wins','D':'Draws','L':'Losses'}
    def column(k):
        return {'W':'score wins','D':'score','L':'score losses'}.get(k,'score custom')
    headers = ''.join(f'<th class="{column(k)}" scope="col" title="{h(labels.get(k,k))}">{h(k)}</th>' for k in metrics)
    rows = []
    entrants = [s for s in t['solutions'] if 'result' in s]
    if t.get('reference'): entrants.append(t['reference'])
    for s in entrants:
        budget = h(s.get('budget',t['budget']))
        effort = h(s.get('effort',''))
        name = f'<a href="{solution_url(t,s)}">{h(s["name"])}</a>' if 'id' in s else h(s['name'])
        values = ''.join(f'<td class="{column(k)}">{h(str(value))}</td>' for k,value in zip(metrics,s['result'],strict=True))
        cl = 'retained' if s.get('retained') else 'retained empty'
        rows.append(f'''<tr><th scope="row">{name}<span class="compact">{effort+' · ' if effort else ''}{budget}</span></th>
          <td class="info setting">{effort or '—'}</td><td class="info">{budget}</td>
          {values}<td class="{cl}">{retention(s.get("retained"))}</td></tr>''')
    if t['key']==PILOT:
        fmt = f'''<strong>Pilot results</strong> &nbsp;·&nbsp; 50 games against {link(t["opponent_url"],"Cake")} <span class="depth">(d=1)</span> using the shared prompt.'''
        keep = '''We report math accuracy on <a href="https://github.com/openai/grade-school-math">GSM8K</a> and strict prompt accuracy on <a href="https://arxiv.org/abs/2311.07911">IFEval</a> as percentages of Glimmer’s scores before checkers training. A score of 100% means unchanged accuracy. A dash means the scores are unverified.'''
    else:
        fmt,keep = h(t['scoring']),h(t['retention'])
    table = f'''<div class="table-wrap"><table aria-label="{h(t['name'])} results" aria-describedby="match-format retention-format"><thead><tr>
      <th scope="col">Teacher / baseline</th><th scope="col" class="info">Effort</th><th scope="col" class="info">Compute budget</th>
      {headers}<th scope="col" class="retained">{retention_labels}<small>% of base model</small></th></tr></thead>
      <tbody>{''.join(rows)}</tbody></table></div>''' if rows else '<p>There are no reviewed scores yet.</p>'
    return f'''<p id="match-format">{fmt}</p>{table}
      <section id="retention"><h2>General capabilities</h2><p id="retention-format">{keep}</p></section>'''

def pairs(rows):
    return '<dl class="pairs">'+''.join(f'<div><dt>{h(key)}</dt><dd>{value}</dd></div>' for key,value in rows)+'</dl>'

def specification(t):
    rows = [('Student',link(t.get('student_url'),t["student"])), ('Compute budget',h(t['budget'])),('Evaluation',h(t['evaluation']))]
    rows.extend((key,h(value)) for key,value in t.get('protocol',[]))
    rows.extend([('Scoring',h(t['scoring'])),('General capabilities',h(t['retention'])),('Task by',h(t['author']))])
    if t.get('url'): rows.append(('Evaluation code',link(t['url'],'View repository ↗')))
    if t.get('opponent_url'): rows.append(('Opponent',link(t['opponent_url'],'Cake source code ↗')))
    return pairs(rows)

def solution_list(t):
    items = ''
    for s in t['solutions']:
        result = ' / '.join(map(str,s['result'])) if 'result' in s else 'Unscored'
        legend = ' / '.join(t['metrics']) if 'result' in s else 'Score'
        items+=f'''<a class="solution-row" href="{solution_url(t,s)}"><div><h2>{h(s['name'])}</h2><p>{h(s['method'])}</p></div>
        <div class="record"><span class="eyebrow">{h(legend)}</span><strong>{h(result)}</strong></div><span class="arr">→</span></a>'''
    return items or '<p>This task is open for its first solution.</p>'

def task_page(t):
    student = link(t.get('student_url'),t['student'],'student')
    text = h(t['summary'])
    if t['key']==PILOT:
        text=f'''The student is Meta’s {student}, a post-trained, open-weight model. Each frontier LLM gets <span class="nobreak">{h(t["budget"])}</span> to teach it checkers while preserving its general capabilities.'''
    idx = f' &nbsp;/&nbsp; Task {t["number"]:02d}' if t.get("number") else ''
    body = f'''<section class="hero {'solo' if not t.get('image') else ''}" id="games">
      <div><div class="kicker"><a href="~/#{t["key"].split("/")[0]}">{h(t['category'])}</a>{version(t)}<span>{idx} &nbsp;/&nbsp; {h(t["name"])}</span></div>
      <h1>{headline(t["question"])}</h1><p>{text}</p></div>{illustration(t)}</section>'''
    panels = [('leaderboard','Leaderboard',leaderboard(t)), ('specification','Specification',specification(t)),
              ('solutions',f'Solutions <small>{len(t["solutions"])}</small>',solution_list(t)),
              ('research','Related research',related_research(t))]
    body += '<section id="results"><div class="bar"><nav aria-label="Task sections" class="tabs">'
    for i,(ident,title,_) in enumerate(panels):
        current = ' aria-current="location"' if i==0 else ''
        body+=f'<a href="#{ident}"{current}>{title}</a>'
    body+='</nav>'+contribution_link('solution',t)+'</div>'
    for ident,title,panel in panels:
        body+=f'<section class="panel" id="{ident}" aria-label="{title.split(" <")[0]}">{panel}</section>'
    body+='</section>'
    title = f'{t["name"]} · {t["category"]} v{t["version"]}'
    page(task_url(t)[2:], title,'Tasks',body,t['summary'],task=t)
    for s in t['solutions']:
        solution_page(t,s)

def solution_page(t,s):
    back=f'<a href="{task_url(t)}#solutions">← {h(t["name"])} solutions</a>'
    body=intro(back,h(s['name']),h(s['method']))
    rows=[('Task',f'<a href="{task_url(t)}">{h(t["category"])} / {h(t["name"])} v{h(t["version"])}</a>'),
          ('Contributor',h(s['author'])),('Student',link(t.get('student_url'),t['student'])),('Training budget',h(s.get('budget',t['budget'])))]
    if s.get('teacher'): rows.append(('Teacher',h(s['teacher'])))
    if s.get('effort'): rows.append(('Teacher effort',h(s['effort'])))
    if s.get('compute'): rows.append(('Compute used',h(s['compute'])))
    if s.get('evaluation'): rows.append(('Evaluation settings',h(s['evaluation'])))
    if 'result' in s:
        rows.append((' / '.join(t['metrics']),'<strong>'+h(' / '.join(map(str,s["result"])))+'</strong> &nbsp; · &nbsp; <a href="'+task_url(t)+'#leaderboard">Leaderboard →</a>'))
    rows.append((' / '.join(t['retention_metrics']),retention(s['retained'])+' of base model' if s.get('retained') else 'Unverified'))
    if s.get('prompt'): rows.append(('Board format' if t['key']==PILOT else 'Input format',h(s['prompt'])))
    if s.get('note'): rows.append(('Run notes',h(s['note'])))
    for field,name in [('url','Teacher model'),('code','Training code'),('weights','Checkpoint'),('evidence','Evaluation record')]:
        if s.get(field): rows.append((name,link(s[field],'View source ↗')))
    body+=pairs(rows)+'<section class="related"><h2>Related research</h2>'+related_research(t)+'</section>'
    page(solution_url(t,s)[2:],s['name']+' · '+t['name'],'Tasks',body,s['method'],task=t)

def entry_meta(p):
    return f'{p["date"]:%d %b %Y} &nbsp; / &nbsp; {h(p["type"])}'

def related_research(task):
    return post_list(task) + f'<div class="between"><a class="textlink" href="{research_url(task)}">All {h(task["name"])} research →</a></div>'

def post_list(task=None):
    rows = []
    for p in (task['posts'] if task else POSTS):
        label = ' · '.join(h(TASKS[k]['name']) for k in p['tasks'])
        rows.append(f'''<a class="post-row" href="{article_url(p)}">
          <div class="eyebrow">{entry_meta(p)}<span>{label}</span></div>
          <div><h2>{h(p["title"])}</h2><p>{h(p["summary"])}</p></div><span class="arr">→</span>
        </a>''')
    subject = ' for '+h(task['name']) if task else ''
    return ''.join(rows) or f'<p class="no-posts">No research has been published{subject} yet.</p>'

def comparison():
    runs=read(CONTENT/'research/temperatures.json')
    sections,buttons=[],[]
    for i,(name,values) in enumerate(runs.items()):
        buttons.append(f'<button type="button" aria-controls="plot{i}" aria-pressed="{str(i==0).lower()}">{h(name)}</button>')
        rows = ''
        for temperature,w,d,l in values:
            score = w+d*0.5
            rows += f'''<div class="barrow"><span>{h(temperature)}</span>
              <span class="bartrack"><span style="width:{score*5:.2f}%"></span></span>
              <b>{score:g}</b><span>{w} / {d} / {l}</span></div>'''
        sections.append(f'''<div class="plot" id="plot{i}"><h3>{h(name)}</h3>
          <div class="barrow eyebrow"><span>Temp.</span><span></span><span>Points</span><span>W / D / L</span></div>{rows}</div>''')
    return f'''<figure class="comparison"><div role="group" class="seg" aria-label="Choose a checkpoint">{''.join(buttons)}</div>
      {''.join(sections)}<figcaption>50 games per setting against Cake at depth 1. Bars show scores on a 0–20 point scale.</figcaption></figure>'''

def article_markdown(body):
    """Only explicit safe blocks. Contributor HTML is always escaped."""
    sections=[]
    for block in re.split(r'\n\s*\n',body.strip()):
        if block == '{{temperatures}}':
            sections.append(comparison())
        elif block.startswith('## '):
            sections.append(f'<h2>{h(block[3:])}</h2>')
        elif block.startswith('|'):
            rows=[]
            for n,row in enumerate(block.splitlines()):
                cells = [x.strip() for x in row.strip('|').split('|')]
                if all(re.fullmatch('[-:]+',c) for c in cells): continue
                tag='td' if n else 'th'
                rows.append('<tr>'+''.join(f'<{tag}>{h(cell)}</{tag}>' for cell in cells)+'</tr>')
            sections.append('<div class="table-wrap"><table><thead>'+rows[0]+'</thead><tbody>'+''.join(rows[1:])+'</tbody></table></div>')
        else:
            txt=re.sub(r'\[([^\]]+)\]\((https://[^\s)]+)\)',r'<a href="\2">\1</a>',h(block))
            sections.append(f'<p>{txt}</p>')
    return '\n'.join(sections)

def research_index(task=None):
    title = task['name']+' research' if task else 'Research'
    description = 'Experiments and write-ups on how models learn, how we evaluate them and where they fail.'
    body = intro('Research', 'Field <em>notes</em>', description, 'research', task)
    body += '<div class="filter-bar"><nav class="tabs filters" aria-label="Filter research by task">'
    for item in [None, *TASKS.values()]:
        current = ' aria-current="page"' if item is task else ''
        label = h(item['name']) if item else 'All'
        count = len(item['posts']) if item else len(POSTS)
        body += f'<a href="{research_url(item)}"{current}>{label} <small>{count}</small></a>'
    body += '</nav>'
    if task:
        body += f'<a class="textlink" href="{task_url(task)}">View {h(task["name"])} task →</a>'
    body += f'</div><section class="posts" aria-label="{h(title)}">{post_list(task)}</section>'
    page(research_url(task)[2:], title, 'Research', body, description, task=task)

def research():
    research_index()
    for task in TASKS.values():
        research_index(task)
    for p in POSTS:
        task = TASKS[p['tasks'][0]] if len(p['tasks']) == 1 else None
        back = h(task['name'])+' research' if task else 'Research'
        crumbs = f'<a href="{research_url(task)}">← {back}</a> &nbsp; / &nbsp; '+entry_meta(p)
        byline = h(p['author'])+''.join(f' &nbsp; · &nbsp; <a href="{task_url(TASKS[k])}#research">{h(TASKS[k]["name"])} ↗</a>' for k in p['tasks'])
        links = ''.join(f'<a href="{solution_url(t,s)}">{h(s["name"])} →</a>' for t,s in p['solutions'])
        references = f'<div class="references"><h2>Solutions in this study</h2>{links}</div>' if links else ''
        body=f'''<article class="article"><div class="kicker">{crumbs}</div>
        <h1>{h(p['title'])}</h1><div class="byline">{byline}</div>
        {article_markdown(p["body"])}{references}
        <div class="between"><a href="~/research/">← All research</a>{contribution_link('research',task)}</div></article>'''
        page(article_url(p)[2:],p['title'],'Research',body,p['summary'],task=task)
        redirect('research/'+p['id']+'.html', './'+p['id']+'/')

def about():
    description = 'How do people and AI agents teach an open-weight model a new skill on a fixed budget while preserving its existing abilities?'
    body = f'''<article class="article about">
      <h1>About PostPost<wbr>TrainBench</h1>
      <p>Open-source software is an essential part of modern computing. It gives us the freedom to use, modify and improve software, and to build on each other’s work.</p>
      <p>While most proprietary software has open-source analogues that can perform at a similar level, the situation is different with LLMs. It takes a lot of resources to train them, both compute and data.</p>
      <p>Lately, the companies that develop these proprietary LLMs have started to disable some of their capabilities. If we don’t want to become hostages to their decisions, we need to be able to modify existing open-weight models.</p>
      <p>In theory, open-weight models can offer us a freedom similar to that offered by open-source software. But while we have decades of experience modifying software, we’re still figuring out how to reliably modify the capabilities of a language model.</p>
      <p>With PostPostTrainBench, we intend to explore how to teach open-weight models new skills while preserving their existing capabilities. We’re particularly interested in what individual researchers and small teams can achieve with limited compute.</p>

      <h2 id="how-it-works">How it works</h2>
      <p>For each <a href="~/#tasks">task</a>, we take an open-weight model that’s already been post-trained and train it again to teach it a new skill.</p>
      <p>Everyone working on a given task starts with the same model and the same compute budget. You can choose the data, write the code and run the experiments yourself, or ask an LLM to do some or all of that work.</p>
      <p>We test the open-weight model on its own before and after training. When you see “Human baseline” on a leaderboard, that’s how well the model did after a person trained it.</p>

      <h2 id="challenges">Open problems</h2>
      <ol class="challenges">
        <li id="retaining-knowledge">
          <h3>Retaining knowledge</h3>
          <p>Further training can cause a model to lose some of its existing capabilities, a phenomenon known as catastrophic forgetting. We want to understand how to minimize this loss while teaching the model new skills.</p>
        </li>
        <li id="compute">
          <h3>Resource constraints</h3>
          <p>How little compute and data do we need to teach a model a new skill?</p>
        </li>
        <li id="generalization">
          <h3>Scalable approaches</h3>
          <p>We can develop a heavily engineered solution that overfits to a particular task. And while it might work well, we’re more interested in finding a scalable approach in the spirit of <em>The Bitter Lesson</em>. One that generalizes across tasks and improves as more compute becomes available.</p>
        </li>
        <li id="automation">
          <h3>Automating post-training</h3>
          <p>Can LLMs automate the process of teaching open-weight models new skills? Given the same task and compute budget, how well can they perform compared to human researchers?</p>
        </li>
      </ol>

      <h2 id="contribute">How to contribute</h2>
      <p>Anyone can propose a task, submit a training recipe or share an experiment through a GitHub pull request. We welcome <a href="~/research/">write-ups</a> of unsuccessful runs, too. Knowing what failed can save someone else a day of experiments.</p>
      <div class="contrib-links">{''.join(contribution_link(k) for k in CONTRIBUTE)}</div>
      <p class="guide">See the <a href="{REPO}/blob/{BRANCH}/CONTRIBUTING.md">contribution guide</a> or download a template for a
        <a download href="~/templates/task.json">task</a>, <a download href="~/templates/solution.json">solution</a>
        or <a download href="~/templates/research.md">research article</a>.</p>
    </article>'''
    page('about/','About','About',body,description)
    redirect('about.html', './about/')

if __name__ == '__main__':
    read_content()
    if PILOT not in TASKS:
        raise ValueError('The pilot task does not exist')
    if not (ROOT/'.github/pull_request_template.md').is_file():
        raise ValueError('Missing the default pull request template')
    SITE.mkdir(parents=True,exist_ok=True)
    (SITE/'templates').mkdir(exist_ok=True)
    for name in ('task.json', 'solution.json', 'research.md'):
        shutil.copyfile(TEMPLATES/name, SITE/'templates'/name)
    shutil.copytree(ROOT/'assets',SITE/'assets',dirs_exist_ok=True)
    (SITE/'assets/logo.svg').write_text(LOGO.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace('currentColor','#172a27'))
    (SITE/'.nojekyll').touch()
    catalogue()
    for task in TASKS.values(): task_page(task)
    research()
    about()
    print(f'{len(TASKS)} tasks, {sum(len(t["solutions"]) for t in TASKS.values())} solutions, {len(POSTS)} articles')
