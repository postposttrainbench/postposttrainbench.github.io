"""Build the static site for previews and GitHub Pages."""
from datetime import date
from hashlib import sha256
from html import escape as h
import json
from functools import lru_cache
from pathlib import Path
import re
import shutil
import statistics
import sys
from urllib.parse import quote, urlencode, urlparse

from markdown_it import MarkdownIt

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

def read_markdown(path):
    """Split the site's single-line metadata from a free-form Markdown body."""
    header, separator, body = path.read_text(encoding='utf-8').partition('\n---\n')
    if not header.startswith('---\n') or not separator or not body.strip():
        raise ValueError(f'{path}: provide metadata between --- lines and a Markdown write-up')
    data = {}
    for line in header.splitlines()[1:]:
        name, sep, value = line.partition(':')
        if not sep or not name or name in data or name == 'body':
            raise ValueError(f'{path}: invalid or duplicate metadata field {name!r}')
        data[name] = value.strip()
    data['body'] = body
    return data

def read_solutions(task, folder):
    submissions = {}
    for path in sorted(folder.glob('*.md')):
        s = read_markdown(path)
        require_text(s, 'author task_version number', path)
        unknown = set(s) - {'number','title','subtitle','task_version','author','compute','result','retained','body'}
        if unknown:
            raise ValueError(f'{path}: unknown solution fields {sorted(unknown)}')
        if s['task_version'] != task['version']:
            raise ValueError(f'{path}: task_version must match {task["key"]} v{task["version"]}')
        if not re.fullmatch('[1-9][0-9]*', s['number']):
            raise ValueError(f'{path}: use a positive integer for the solution number')
        n = int(s['number'])
        if n in submissions:
            raise ValueError(f'{path}: duplicate solution number #{n:03d}. Use the next available number for this task.')
        s['number'] = n
        s['id'] = slug(path.stem)
        for field in ('result','retained'):
            if field in s:
                try:
                    s[field] = json.loads(s[field])
                except json.JSONDecodeError as exc:
                    raise ValueError(f'{path}: use a JSON object for {field}') from exc
                if not isinstance(s[field], dict):
                    raise ValueError(f'{path}: use a JSON object for {field}')
        normalize_scores(task, s, path)
        submissions[n] = s
    return [submissions[n] for n in sorted(submissions)]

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
                require_text(t['reference'], 'note', path)
        t['solutions'] = read_solutions(t, path.parent/'solutions')
        TASKS[key] = t
    for path in sorted((CONTENT/'research').glob('*.md')):
        p = read_markdown(path)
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
        number = max((s['number'] for s in task['solutions']), default=0) + 1
        text = (TEMPLATES/'solution.md').read_text(encoding='utf-8')
        text = text.replace('<Next solution number>', str(number)).replace('<Task version>', task['version'])
        text = text.replace('<Task scores>', json.dumps(dict.fromkeys(task['metrics']), ensure_ascii=False))
        text = text.replace('<Retention percentages>', json.dumps(dict.fromkeys(task['retention_metrics']), ensure_ascii=False))
        return f'content/tasks/{task["key"]}/solutions/my-solution.md', text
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

def page(path, title, active, body, description='How can we teach open-weight models new skills while preserving their existing capabilities?', *, task=None):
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
    return ' <span>/</span> '.join(f'{int(n)}%' if n == int(n) else f'{n:.2f}%' for n in v)

def solution_number(s):
    return f'Solution #{s["number"]:03d}'

def solution_label(s):
    if not s.get('title'):
        return solution_number(s)
    return f'<span class="solution-number">#{s["number"]:03d}</span> {h(s["title"])}'

def record(t,s):
    if 'result' not in s:
        return 'Result', 'Unscored'
    return ' / '.join(t['metrics']), ' / '.join(map(str, s['result']))

def leaderboard(t):
    metrics = t['metrics']
    retention_labels = h(' / '.join(t['retention_metrics']))
    labels = {'W':'Wins','D':'Draws','L':'Losses'}
    def column(k):
        return {'W':'score wins','D':'score','L':'score losses'}.get(k,'score custom')
    headers = ''.join(f'<th class="{column(k)}" scope="col" title="{h(labels.get(k,k))}">{h(k)}</th>' for k in metrics)
    rows = []
    entrants = [s for s in t['solutions'] if 'result' in s]
    if t['key'] == PILOT:
        win, draw = (metrics.index(key) for key in ('W', 'D'))
        entrants.sort(key=lambda s: 2 * s['result'][win] + s['result'][draw], reverse=True)
    has_usage = any(s.get('compute') for s in entrants)
    compute_label = 'Compute used' if has_usage else 'Compute budget'
    if t.get('reference'): entrants.append(t['reference'])
    for s in entrants:
        if 'id' in s:
            name = f'<a href="{solution_url(t,s)}">{solution_label(s)}</a>'
            if s.get('subtitle'):
                name += f'<small class="solution-subtitle">{h(s["subtitle"])}</small>'
            author = h(s['author'])
            compute = h(s.get('compute') or '—') if has_usage else h(t['budget'])
            compact = f'{author}<br>{compute}'
        else:
            name, author = h(s['name']), '—'
            compact = compute = h(s.get('compute' if has_usage else 'budget','—'))
        scores = s.get('result', ['—'] * len(metrics))
        values = ''.join(f'<td class="{column(k)}">{h(str(value))}</td>' for k,value in zip(metrics,scores,strict=True))
        cl = 'retained' if s.get('retained') else 'retained empty'
        rows.append(f'''<tr><th scope="row">{name}<span class="compact">{compact}</span></th>
          <td class="info">{author}</td><td class="info">{compute}</td>
          {values}<td class="{cl}">{retention(s.get("retained"))}</td></tr>''')
    if t['key']==PILOT:
        fmt = f'''Each checkpoint plays 50 games against {link(t["opponent_url"],"Cake")} at depth 1 using its original gameplay prompt <span class="nobreak">at T = 0.3.</span>'''
        retention_section = ''
    else:
        fmt = h(t['scoring'])
        retention_section = f'''<section id="retention"><h2>General capabilities</h2><p id="retention-format">{h(t['retention'])}</p></section>'''
    note = (t.get('reference') or {}).get('note')
    description = 'match-format' + (' retention-format' if retention_section else '') + (' baseline-note' if note else '')
    table = f'''<div class="table-wrap"><table aria-label="{h(t['name'])} results" aria-describedby="{description}"><thead><tr>
      <th scope="col">Solution</th><th scope="col" class="info">Author</th><th scope="col" class="info">{compute_label}</th>
      {headers}<th scope="col" class="retained">{retention_labels}<small>% of base model</small></th></tr></thead>
      <tbody>{''.join(rows)}</tbody></table></div>''' if rows else '<p>There are no reviewed scores yet.</p>'
    if note:
        table += f'<p id="baseline-note">{h(note)}</p>'
    return f'<p id="match-format">{fmt}</p>{table}{retention_section}'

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
        legend, result = record(t,s)
        credit = f'by {h(s["author"])}'
        if s.get('subtitle'):
            credit = f'{h(s["author"])}<span class="solution-subline">{h(s["subtitle"])}</span>'
        items+=f'''<a class="solution-row" href="{solution_url(t,s)}">
          <div><h2>{solution_label(s)}</h2><p>{credit}</p></div>
          <div class="record"><span class="eyebrow">{h(legend)}</span><strong>{h(result)}</strong></div>
          <span class="arr" aria-hidden="true">→</span></a>'''
    return items or '<p>This task is open for its first solution.</p>'

def task_page(t):
    student = link(t.get('student_url'),t['student'],'student')
    text = h(t['summary'])
    if t['key']==PILOT:
        text=f'''You have <span class="nobreak">{h(t["budget"])}</span> to train Meta’s {student} to beat Cake while preserving its math and instruction-following skills.'''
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
    number = solution_number(s)
    title = s.get('title') or number
    tag = f' &nbsp; / &nbsp; {number}' if s.get('title') else ''
    task = task_url(t)
    legend, result = record(t,s)
    if 'result' in s:
        legend = 'Leaderboard · ' + legend
    kept = retention(s['retained']) if s.get('retained') else 'Unverified'
    compute = ('Compute used',s['compute']) if s.get('compute') else ('Compute budget',t['budget'])
    links = ''.join(f'<a href="{article_url(p)}">{h(p["title"])} →</a>'
                    for p in t['posts'] if (t,s) in p['solutions'])
    related = f'<div class="references"><h2>Related research</h2>{links}</div>' if links else ''
    body = f'''<article class="article submission">
      <div class="kicker"><a href="{task}#solutions">← {h(t["name"])} solutions</a>{version(t)}{tag}</div>
      <h1>{h(title)}</h1><div class="byline">by {h(s["author"])} &nbsp; · &nbsp; {link(t.get("student_url"),t["student"])}</div>
      <dl class="stats">
        <div><dt>{h(legend)}</dt><dd>{result}</dd></div>
        <div><dt>{h(" / ".join(t["retention_metrics"]))} · % of base</dt><dd>{kept}</dd></div>
        <div><dt>{compute[0]}</dt><dd>{h(compute[1])}</dd></div>
      </dl>
      {article_markdown(s["body"])}{related}
      <div class="between"><a href="{task}#leaderboard">View leaderboard →</a>
        <a href="{task}#specification">Task specification →</a></div>
    </article>'''
    description = f'{number} for {t["name"]} by {s["author"]}. {legend} {result}.'
    page(solution_url(t,s)[2:],title+' · '+t['name'],'Tasks',body,description,task=t)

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

def temperature_results(series, temperatures, links):
    """Pool all 50-game runs, including the temperatures shown only in the table."""
    outcomes = read(CONTENT/'research/temperature-outcomes.json')
    if outcomes.keys() != series.keys() or any(set(data) != set(temperatures) for data in outcomes.values()):
        raise ValueError('Check the outcome table against the temperature sweep')
    headers = ''.join(
        f'<th scope="colgroup" colspan="3" class="curve-{i}"><i class="sweep-dot"></i>{links[key]}</th>'
        for i, key in enumerate(series))
    columns = ''.join(f'<th scope="col" aria-label="{label}">{label[0]}</th>'
                      for name in series for label in ('Wins', 'Draws', 'Losses'))
    rows = []
    for t in temperatures:
        runs = len(next(iter(series.values()))[t])
        cells = []
        for name, scores in series.items():
            record = outcomes[name][t]
            if (not isinstance(record, dict) or set(record) != set('WDL') or
                    any(type(v) is not int or v < 0 for v in record.values()) or
                    len(scores[t]) != runs or sum(record.values()) != 50 * runs or
                    record['W'] + record['D'] / 2 != sum(scores[t])):
                raise ValueError(f'Check W/D/L for {name} at temperature {t}')
            for key in 'WDL':
                n = record[key]
                average = f'{n / runs:.1f}'
                cells.append(f'<td data-total="{n}" data-average="{average}">{average}</td>')
        rows.append(f'<tr data-temperature="{t}"><th scope="row">{t}</th><td>{runs}</td>{"".join(cells)}</tr>')
    return f'''<div class="wdl">
      <div class="wdl-head" id="game-results">
        <strong>Wins, draws and losses</strong>
        <div class="wdl-switch" role="group" aria-label="Outcome display" hidden>
          <button type="button" data-mode="average" aria-pressed="true">Per 50 games</button>
          <button type="button" data-mode="total" aria-pressed="false">Totals</button>
        </div>
      </div>
      <div class="table-wrap">
        <table aria-label="Wins, draws and losses by temperature and checkpoint">
          <colgroup span="2"></colgroup>{'<colgroup span="3"></colgroup>' * len(series)}
          <thead><tr><th scope="col" rowspan="2" aria-label="Temperature">Temp.</th>
            <th scope="col" rowspan="2" aria-label="Runs per checkpoint">Runs</th>{headers}</tr>
            <tr>{columns}</tr></thead>
          <tbody>{''.join(rows)}</tbody>
        </table>
      </div>
      <div class="wdl-note">Each checkpoint played 50 games per run. The table also includes the single runs at T = 0.5 and 1.0.</div>
    </div>'''


def comparison(solutions):
    """Plot each checkpoint on the same numeric axis. Each input is a 50-game score."""
    series = read(CONTENT/'research/temperatures.json')
    # Key measurements by the permanent solution ID, independent of display names.
    entries = {s['id']: s for t, s in solutions if t['key'] == PILOT}
    if not series.keys() <= entries.keys():
        raise ValueError('Include every Checkers solution in the temperature sweep in the article references')
    names = {key: solution_number(s) for key, s in entries.items()}
    links = {key: f'<a href="{solution_url(TASKS[PILOT], s)}">{h(names[key])}</a>' for key, s in entries.items()}
    run_counts = {'0': 1, '0.1': 5, '0.2': 5, '0.3': 5, '0.45': 5, '0.5': 1, '0.8': 5, '1.0': 1}
    # Plot the greedy baseline and repeated runs on a linear temperature axis.
    temperatures = [t for t, count in run_counts.items() if t == '0' or count > 1]
    positions = [100 * float(t) / float(temperatures[-1]) for t in temperatures]
    ceiling = 18
    legend, lines, marks, buttons = [], [], [], []
    labels = {t: [] for t in temperatures}
    values = {t: [] for t in temperatures}
    grid = ''.join(f'<span class="sweep-grid" style="bottom:{100*y/ceiling:g}%"><span>{y}</span></span>'
                   for y in range(0, ceiling+1, 3))
    for index,(key,runs) in enumerate(series.items()):
        name = names[key]
        if runs.keys() != run_counts.keys():
            raise ValueError(f'Check temperature settings for {name}')
        for t, count in run_counts.items():
            if len(runs[t]) != count or any(type(s) not in (int,float) or not 0 <= s <= 50 for s in runs[t]):
                raise ValueError(f'Check the {count} match scores for {name} at {t}')
        cls = f'curve-{index}'
        path = []
        for t,x in zip(temperatures,positions):
            scores = runs[t]
            count = len(scores)
            mean = statistics.mean(scores)
            # Two-sided Student t interval across the five independent match scores (df=4).
            error = 2.776445105 * statistics.stdev(scores) / count**0.5 if count == 5 else 0
            if mean-error < 0 or mean+error > ceiling:
                raise ValueError('Expand the temperature plot scale to fit the scores and intervals')
            value = f'{mean:.1f}'
            values[t].append(value)
            label = f'{name} {value}'
            if error:
                label += f' (95% CI {mean-error:.1f} to {mean+error:.1f})'
            labels[t].append(label)
            y = mean * 100 / ceiling
            path.append(f'{x:g},{100-y:.4f}')
            if error:
                marks.append(f'<i class="whisker {cls}" style="left:{x:g}%;bottom:{y:.4f}%;height:{200*error/ceiling:.4f}%"></i>')
            single = ' single' if count == 1 else ''
            marks.append(f'<i class="sweep-dot {cls}{single}" style="left:{x:g}%;bottom:{y:.4f}%"></i>')
        lines.append(f'<polyline class="{cls}" points="{" ".join(path)}" vector-effect="non-scaling-stroke"/>')
        legend.append(f'<span class="{cls}"><i class="sweep-dot"></i>{links[key]} <b>{values["0.1"][-1]}</b></span>')

    for i,(t,x) in enumerate(zip(temperatures,positions)):
        left = (positions[i-1]+x)/2 if i else -3
        right = (positions[i+1]+x)/2 if i+1 < len(positions) else 103
        label = f'Temperature {t}' + (' (greedy)' if t=='0' else '') + '. ' + '. '.join(labels[t])
        buttons.append(f'''<button type="button" class="sweep-pick" aria-pressed="{str(t=="0.1").lower()}"
          data-temp="{t}" data-values="{" ".join(values[t])}" aria-label="{h(label)}"
          style="left:{left:g}%;width:{right-left:g}%;--tick:{100*(x-left)/(right-left):.4f}%">
          <span>{t}</span></button>''')
    return f'''<div class="sweep">
      <figure id="temperature-chart" aria-label="Score by decoding temperature">
        <div class="sweep-head"><strong>Points per 50 games</strong><span>Temperature <output>0.1</output></span></div>
        <div class="sweep-key">{''.join(legend)}</div>
        <div class="sweep-plot">
          <div aria-hidden="true">{grid}<svg viewBox="0 0 100 100" preserveAspectRatio="none">{''.join(lines)}</svg>{''.join(marks)}</div>
          <div role="group" aria-label="Select a temperature">{''.join(buttons)}</div>
        </div>
        <div class="sweep-axis">Temperature</div>
      </figure>
      {temperature_results(series, run_counts.keys(), links)}
    </div>'''


class SiteMarkdown(MarkdownIt):
    def validateLink(self, url):
        if re.fullmatch(r'\.\./\.\./assets/[a-z0-9-]+\.zip', url):
            return (ROOT/'assets'/Path(url).name).is_file()
        return url.startswith('https://') and bool(urlparse(url).hostname)


MARKDOWN = SiteMarkdown('commonmark', {'html':False}).enable('table')


def render_fence(renderer, tokens, idx, options, env):
    """Distinguish the trainer's assignment from the player's board input."""
    token = tokens[idx]
    labels = {'prompt': 'Original training assignment', 'gameplay': 'Gameplay prompt · first move as Red'}
    kind = token.info.strip()
    if kind not in labels:
        return renderer.fence(tokens, idx, options, env)
    return (f'<details class="assignment" data-prompt="{kind}"><summary>{labels[kind]}</summary>'
            f'<div>{h(token.content.rstrip())}</div></details>\n')


MARKDOWN.add_render_rule('fence', render_fence)


def article_markdown(body):
    """Render contributor Markdown with HTML disabled and scrollable tables."""
    rendered = MARKDOWN.render(body)
    return (rendered.replace('href="https://postposttrainbench.github.io/tasks/', 'href="~/tasks/')
                    .replace('<table>', '<div class="table-wrap"><table>')
                    .replace('</table>', '</table></div>'))


def research_markdown(body, solutions):
    """Use the italic paragraph after a figure marker as its caption."""
    def figure(match):
        name, caption = match.groups()
        if name == 'temperatures':
            markup = comparison(solutions)
        else:
            markup = (TEMPLATES/'white-opening.html').read_text(encoding='utf-8')
        if caption:
            markup = markup.replace('</figure>', f'<figcaption>{caption}</figcaption>\n</figure>')
        return markup

    # Keep inline links in the caption, which Markdown has already rendered.
    marker = r'<p>\{\{(temperatures|white-opening)\}\}</p>(?:\s*<p><em>(.+?)</em></p>)?'
    return re.sub(marker, figure, article_markdown(body))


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
        links = ''.join(f'<a href="{solution_url(t,s)}">{solution_label(s)} →</a>' for t,s in p['solutions'])
        references = f'<div class="references"><h2>Solutions in this study</h2>{links}</div>' if links else ''
        body=f'''<article class="article"><div class="kicker">{crumbs}</div>
        <h1>{h(p['title'])}</h1><div class="byline">{byline}</div>
        {research_markdown(p["body"], p["solutions"])}{references}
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
      <p>PostPostTrainBench consists of a collection of tasks and their solutions.</p>
      <p>Each <a href="~/#tasks">task</a> defines a skill we want to teach an existing open-weight model, a compute budget and an evaluation protocol.</p>
      <p>A solution describes how the model was trained and what results were achieved. Solutions can be developed by human researchers, LLMs or a combination of both.</p>
      <p>We evaluate how well the model has learned the new skill and how much of its original capabilities it has retained.</p>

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
        <a download href="~/templates/task.json">task</a>, <a download href="~/templates/solution.md">solution</a>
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
    (SITE/'templates/solution.md').write_text(starter('solution')[1], encoding='utf-8')
    for name in ('task.json', 'research.md'):
        shutil.copyfile(TEMPLATES/name, SITE/'templates'/name)
    shutil.copytree(ROOT/'assets',SITE/'assets',dirs_exist_ok=True)
    (SITE/'assets/logo.svg').write_text(LOGO.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace('currentColor','#172a27'))
    (SITE/'.nojekyll').touch()
    catalogue()
    for task in TASKS.values(): task_page(task)
    research()
    about()
    print(f'{len(TASKS)} tasks, {sum(len(t["solutions"]) for t in TASKS.values())} solutions, {len(POSTS)} articles')
