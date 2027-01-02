"""Exercise the same links, source files and build used by contributors and Pages."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
EDITOR = 'https://github.com/postposttrainbench/postposttrainbench.github.io/new/main?'
CHECKERS = 'content/tasks/games/checkers'
CHECKERS_PAGE = 'tasks/games/checkers/index.html'
SOLUTION = CHECKERS + '/solutions/my-solution.md'


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.urls = []
        self.files = {}
        self.redirect = False
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'link' and attrs.get('rel') == 'canonical':
            self.redirect = True
        if 'id' in attrs:
            self.ids.add(attrs['id'])
        for key in ('href', 'src'):
            if key not in attrs:
                continue
            url = attrs[key]
            self.urls.append(url)
            if url.startswith(EDITOR):
                params = parse_qs(urlsplit(url).query, strict_parsing=True)
                self.files[params['filename'][0]] = params['value'][0]


def build(root, out):
    return subprocess.run([sys.executable, '-B', 'build.py', str(out)], cwd=root,
                          capture_output=True, text=True)


def fill(text):
    return re.sub(r'<[^<>\n]+>', 'Example', text)


def solution_fields(text):
    header = text.split('---\n')[1]
    fields = {k: v.strip() for k,v in (line.split(':',1) for line in header.splitlines())}
    for k in ('result','retained'):
        fields[k] = json.loads(fields[k])
    return fields


class TestContributions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.preview = Path(temp.name).resolve() / 'site'
        result = build(ROOT, cls.preview)
        if result.returncode:
            raise AssertionError(result.stderr)
        cls.files = Page(cls.preview / CHECKERS_PAGE).files

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.site = self.root / 'site'
        for path in ('build.py', 'checks.py', '.github/pull_request_template.md'):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, self.root / path)
        for directory in ('assets', 'content', 'templates'):
            shutil.copytree(ROOT / directory, self.root / directory)

    def write(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding='utf-8')

    def solution(self, slug='example-run', body=None, **fields):
        data = solution_fields(fill(self.files[SOLUTION]))
        data.update(title='Example run', author='@someone', compute='6 H100 GPU-hours')
        data.update(fields)
        if body is None:
            body = fill(self.files[SOLUTION]).split('---\n',2)[2]+'\n[Evidence](https://example.org/evaluation)'
        header = '\n'.join(f'{k}: {json.dumps(v) if isinstance(v,dict) else v}' for k,v in data.items())
        self.write(SOLUTION.replace('my-solution', slug), f'---\n{header}\n---\n{body}')

    def check_build(self, error=None):
        result = build(self.root, self.site)
        if error is None:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)

    def test_links_and_templates(self):
        pages = {file: Page(file) for file in self.preview.rglob('*.html')}
        for path, page in pages.items():
            if not page.redirect:
                self.assertTrue(page.files, path)
            for url in page.urls:
                self.assertNotIn('/issues/new', url)
                parts = urlsplit(url)
                if parts.scheme:
                    self.assertEqual(parts.scheme, 'https', url)
                    continue
                target = (path.parent / parts.path).resolve() if parts.path else path
                if target.is_dir():
                    target = target / 'index.html'
                self.assertTrue(target.is_relative_to(self.preview) and target.is_file(), (path, url))
                if target in pages:
                    self.assertFalse(pages[target].redirect, (path, url))
                if parts.fragment:
                    self.assertIn(parts.fragment, pages[target].ids, (path, url))
        self.assertIn('content/tasks/games/my-task/task.json', self.files)
        self.assertIn('content/research/my-article.md', self.files)
        self.assertIn('tasks: games/checkers', self.files['content/research/my-article.md'])
        self.assertEqual(self.files[SOLUTION], (self.preview/'templates/solution.md').read_text())
        solution = solution_fields(self.files[SOLUTION])
        self.assertEqual(solution['title'], '')
        self.assertNotIn('teacher', solution)
        self.assertNotIn('method', solution)
        self.assertEqual(solution['result'], dict.fromkeys(['W', 'D', 'L']))
        self.assertEqual(solution['retained'], dict.fromkeys(['GSM8K', 'IFEval']))

    def test_publish_all_three_contributions(self):
        name = 'content/tasks/games/my-task/task.json'
        task = json.loads(fill(self.files[name]))
        task.update(name='Example task', version='0.7', metrics=['Points'], retention_metrics=['Math'])
        self.write(name.replace('my-task', 'example-task'), json.dumps(task))
        self.solution(result={'D': 3, 'L': 38, 'W': 9}, retained={'IFEval': 96, 'GSM8K': 101})
        article = self.files['content/research/my-article.md'].replace('<Article title>', 'Example study')
        self.write('content/research/example-study.md', fill(article) + '\n<script>unsafe()</script>')
        self.check_build()
        self.assertIn('Example task', (self.site / 'index.html').read_text())
        extra = Page(self.site / 'tasks/games/example-task/index.html')
        new_solution = solution_fields(extra.files[SOLUTION.replace('checkers', 'example-task')])
        self.assertEqual(new_solution['number'], '1')
        self.assertEqual(new_solution['task_version'], '0.7')
        self.assertEqual(new_solution['result'], {'Points': None})
        self.assertEqual(new_solution['retained'], {'Math': None})
        task_page = (self.site / CHECKERS_PAGE).read_text()
        self.assertIn('Example study', task_page)
        self.assertIn('Example run', task_page.split('</table>')[0])
        self.assertIn('Compute used', task_page.split('</table>')[0])
        self.assertIn('6 H100 GPU-hours', task_page.split('</table>')[0])
        self.assertIn('@someone', task_page.split('id="solutions"')[1])
        detail = (self.site / 'tasks/games/checkers/solutions/example-run.html').read_text()
        self.assertIn('9 / 3 / 38', detail)
        self.assertIn('101% <span>/</span> 96%', detail)
        self.assertIn('https://example.org/evaluation', detail)
        self.assertIn('Example study', (self.site / 'research/index.html').read_text())
        self.assertIn('&lt;script&gt;', (self.site / 'research/example-study/index.html').read_text())
        self.assertIn('./example-study/', Page(self.site / 'research/example-study.html').urls)
        self.assertIn('Example study', (self.site / 'research/checkers/index.html').read_text())
        empty = (self.site / 'research/example-task/index.html').read_text()
        self.assertNotIn('Example study', empty)
        self.assertIn('No research has been published for Example task', empty)

    def test_catalogue_and_legacy_links(self):
        home = (self.preview / 'index.html').read_text()
        self.assertNotIn('Task catalog', home)
        catalog = home.split('id="tasks"', 1)[1].split('class="tasklist"', 1)[0]
        self.assertIn('aria-label="Task categories"', catalog)
        self.assertIn('Propose a task', catalog)
        self.assertNotIn('<table', home)
        self.assertIn('href="./tasks/games/checkers/"', home)
        self.assertIn('href="./research/checkers/"', home)
        self.assertIn('id="leaderboard"', (self.preview / CHECKERS_PAGE).read_text())
        self.assertIn('../', Page(self.preview / 'tasks/index.html').urls)
        self.assertIn('./about/', Page(self.preview / 'about.html').urls)
        self.assertIn('./', Page(self.preview / 'index.html').urls)

    def test_research_filters_include_shared_and_standalone_articles(self):
        task = json.loads(fill(self.files['content/tasks/games/my-task/task.json']))
        task.update(name='Example task')
        self.write('content/tasks/games/example-task/task.json', json.dumps(task))
        source = fill(self.files['content/research/my-article.md'])
        for path, tasks in [('shared-study', 'games/checkers, games/example-task'),
                            ('single-study', 'games/example-task'), ('standalone-study', '')]:
            self.write(f'content/research/{path}.md', source.replace(
                'tasks: games/checkers\n', f'tasks: {tasks}\n' if tasks else ''))
        self.check_build()
        for route, expected in [('', {'shared-study', 'single-study', 'standalone-study'}),
                                ('checkers/', {'shared-study'}),
                                ('example-task/', {'shared-study', 'single-study'})]:
            path = self.site / 'research' / route / 'index.html'
            listing = path.read_text()
            articles = re.findall(r'class="post-row" href="[^"]*/research/([^/]+)/"', listing)
            self.assertEqual(len(articles), len(set(articles)))
            self.assertEqual(set(articles) & {'shared-study', 'single-study', 'standalone-study'}, expected)
            active = re.search(r'<a href="[^"]*/research/([^"]*)" aria-current="page">', listing)
            self.assertEqual(active.group(1), route)
            template = Page(path).files['content/research/my-article.md']
            if route:
                self.assertIn('tasks: games/' + route.rstrip('/'), template)
            else:
                self.assertNotIn('tasks:', template)
        self.assertEqual(len(list(self.site.rglob('shared-study/index.html'))), 1)

    def test_reject_article_shadowing_a_filter(self):
        self.write('content/research/checkers.md', fill(self.files['content/research/my-article.md']))
        self.check_build('article path conflicts with a task filter')

    def test_checkers_article_and_opening_figure(self):
        post = self.preview/'research/temperature-and-checkers/index.html'
        html = post.read_text()
        self.assertNotIn('{{white-opening}}', html)
        title = 'Why did randomness help in checkers?'
        self.assertIn(f'<h1>{title}</h1>', html)
        for listing in ('research/index.html', 'research/checkers/index.html', CHECKERS_PAGE):
            self.assertIn(title, (self.preview/listing).read_text())
        self.assertIn('<figcaption>For each position, we sampled 128 moves from '
                      '<a href="../../tasks/games/checkers/solutions/human-baseline.html">Solution #001</a>', html)
        for move in ('h8','b6'):
            self.assertIn(f'aria-controls="after-{move}"',html)
            self.assertIn(f'after-{move}', Page(post).ids)
            self.assertIn(f'../../assets/white-{move}.svg',Page(post).urls)
        self.assertNotIn('.zip', html)
        self.assertNotIn('Gemini', html)
        self.assertNotIn('gemini-4-neon', html)
        self.assertNotIn('Reference solution', html)
        self.assertNotIn('reference checkpoint', html)
        for slug, label in [('human-baseline', 'Solution #001'), ('gpt-6-3-astra', 'Solution #003')]:
            url = f'../../tasks/games/checkers/solutions/{slug}.html'
            link = f'<a href="{url}">{label}</a>'
            for start, end in [('<article', '</p>'), ('class="sweep-key"', '</div>'),
                               ('class="wdl"', '</thead>'), ('Playing from 157 openings', '</table>')]:
                section = html.split(start, 1)[1].split(end, 1)[0]
                self.assertIn(link, section)
            self.assertIn(url, html.split('Solutions in this study')[1])
        self.assertNotIn('human-trained',html)

    def test_temperature_sweep(self):
        post = self.preview/'research/temperature-and-checkers/index.html'
        html = post.read_text()
        self.assertNotIn('{{temperatures}}', html)
        self.assertLess(html.index('class="sweep"'),html.index('class="comparison third-move"'))
        self.assertIn('<figcaption>A win earns one point and a draw half a point.', html)
        self.assertNotIn('each checkpoint’s original gameplay prompt', html)
        self.assertNotIn('../../tasks/games/checkers/#leaderboard', Page(post).urls)
        sections = ['class="wdl"', 'Two positions in 50 games', 'An example from White’s third move',
                    'class="comparison third-move"', 'Solution #003</a> made the same third move', 'Playing from 157 openings']
        positions = [html.index(section) for section in sections]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('between 38 and 43 distinct positions', html)
        self.assertIn('Solution #003</a> reached between 16 and 20', html)
        self.assertEqual(html.count('<polyline class="curve-'),2)
        self.assertEqual(html.count('class="sweep-pick"'),6)
        self.assertEqual(html.count('class="whisker '),10)
        self.assertEqual(html.count(' single"'),2)
        for line in re.findall(r'<polyline class="curve-\d+" points="([^"]+)"',html):
            self.assertEqual([float(p.split(',')[0]) for p in line.split()],
                             [0, 12.5, 25, 37.5, 56.25, 100])
        scores = dict(re.findall(r'data-temp="([^"]+)" data-values="([^"]+)"',html))
        self.assertEqual(scores, {
            '0':'0.0 2.0', '0.1':'12.7 9.4', '0.2':'13.3 8.5', '0.3':'13.6 7.3',
            '0.45':'10.4 5.3', '0.8':'5.4 1.2',
        })

    def test_temperature_outcomes(self):
        html = (self.preview/'research/temperature-and-checkers/index.html').read_text()
        table = html.split('<div class="wdl">', 1)[1].split('</table>', 1)[0]
        self.assertIn('data-mode="average" aria-pressed="true">Per 50 games</button>', table)
        self.assertIn('data-mode="total" aria-pressed="false">Totals</button>', table)
        self.assertIn('aria-label="Runs per checkpoint">Runs</th>', table)
        self.assertEqual(table.count('scope="row"'), 8)
        self.assertEqual(table.count('data-total='), 48)
        rows = dict(re.findall(r'<th scope="row">([\d.]+)</th>(.*?)</tr>', table))
        self.assertEqual(list(rows), ['0', '0.1', '0.2', '0.3', '0.45', '0.5', '0.8', '1.0'])
        self.assertEqual(re.findall(r'<tr data-temperature="([^"]+)">', table), list(rows))
        for temp, row in rows.items():
            runs = int(re.search(r'<td>(\d+)</td>', row)[1])
            self.assertEqual(runs, 1 if temp in ('0', '0.5', '1.0') else 5)
            totals = [int(n) for n in re.findall(r'data-total="(\d+)"', row)]
            self.assertEqual([sum(totals[:3]), sum(totals[3:])], [50 * runs, 50 * runs])
            averages = [f'{n / runs:.1f}' for n in totals]
            self.assertEqual(re.findall(r'data-average="([\d.]+)"', row), averages)
            self.assertEqual(re.findall(r'<td [^>]+>([\d.]+)</td>', row), averages)
        self.assertEqual(re.findall(r'data-total="(\d+)"', rows['0.1']),
                         ['51', '25', '174', '24', '46', '180'])

    def test_temperature_outcomes_must_match_chart(self):
        path = 'content/research/temperature-outcomes.json'
        outcomes = json.loads((self.root/path).read_text())
        outcomes['human-baseline']['0.1'] = {'W': 52, 'D': 25, 'L': 173}
        self.write(path, json.dumps(outcomes))
        self.check_build('Check W/D/L for human-baseline at temperature 0.1')

    def test_unscored_solution_stays_off_leaderboard(self):
        self.solution()
        self.check_build()
        task_page = (self.site / CHECKERS_PAGE).read_text()
        self.assertNotIn('Example run', task_page.split('</table>')[0])
        self.assertIn('Example run', task_page.split('id="solutions"')[1])
        self.assertIn('Unscored', task_page.split('id="solutions"')[1])
        self.assertIn('Unverified', (self.site / 'tasks/games/checkers/solutions/example-run.html').read_text())

    def test_optional_title_repeated_titles_and_persistent_numbers(self):
        first = int(solution_fields(self.files[SOLUTION])['number'])
        self.solution(slug='z-last', title='', result={'W':2,'D':3,'L':45})
        self.solution(slug='a-first', number=first+4, title='Same title')
        self.solution(slug='another', number=first+5, title='Same title')
        self.check_build()
        page = self.site/CHECKERS_PAGE
        html = page.read_text()
        name = f'Solution #{first:03d}'
        self.assertIn(name, html.split('</table>')[0])
        listing = html.split('id="solutions"')[1]
        self.assertEqual(listing.count('Same title'),2)
        self.assertLess(listing.index(name),listing.index(f'#{first+4:03d}'))
        self.assertIn(f'#{first+5:03d}', listing)
        self.assertIn(f'<h1>{name}</h1>',(page.parent/'solutions/z-last.html').read_text())
        self.assertEqual(solution_fields(Page(page).files[SOLUTION])['number'],str(first+6))

    def test_number_collisions(self):
        self.solution(slug='first')
        self.solution(slug='second')
        self.check_build('duplicate solution number')

    def test_long_form_markdown_and_escaping(self):
        body = """We tried **two stages**.

## Training

1. Prepare data.
2. Train with `seed=42`.

### Agent instructions

```text
First line

Last line
```

| Step | Accuracy |
|---|---|
| 4 | 70% |

![Diagram](https://example.org/diagram.png)

<script>unsafe()</script>

[invalid](javascript:alert)

[logs](https://example.org/logs)
"""
        self.solution(body=body, author='<script>author</script>', title='T < 0.1 & T > 1')
        self.check_build()
        html = (self.site / 'tasks/games/checkers/solutions/example-run.html').read_text()
        for token in ('<strong>two stages</strong>', '<h3>Agent instructions</h3>', '<ol>',
                      '<code>seed=42</code>','First line\n\nLast line','<td>70%</td>',
                      'src="https://example.org/diagram.png"', 'href="https://example.org/logs"',
                      '&lt;script&gt;unsafe()', 'T &lt; 0.1 &amp; T &gt; 1'):
            self.assertIn(token,html)
        self.assertNotIn('href="javascript:', html)
        self.assertNotIn('<script>author',html)
        self.assertNotIn('<script>unsafe',html)
        self.assertNotIn('two stages',(self.site/CHECKERS_PAGE).read_text())

    def test_assignment_prompt_is_collapsible_and_escaped(self):
        self.solution(body='```prompt\nPick <one> & **only** one.\n\n</div><script>unsafe()</script>\n```\n')
        self.check_build()
        html = (self.site / 'tasks/games/checkers/solutions/example-run.html').read_text()
        self.assertIn('<details class="assignment" data-prompt="prompt"><summary>Original training assignment</summary>',html)
        self.assertIn('Pick &lt;one&gt; &amp; **only** one.\n\n&lt;/div&gt;&lt;script&gt;unsafe()&lt;/script&gt;',html)
        self.assertNotIn('<script>unsafe',html)

    def test_gameplay_prompt_is_separate_from_assignment(self):
        self.solution(body='```gameplay\nExample board <A> & <B>\n```\n')
        self.check_build()
        html = (self.site / 'tasks/games/checkers/solutions/example-run.html').read_text()
        self.assertIn('data-prompt="gameplay"><summary>Gameplay prompt · first move as Red</summary>',html)
        self.assertIn('Example board &lt;A&gt; &amp; &lt;B&gt;',html)
        self.assertNotIn('Original training assignment',html)

    def test_checkers_leaderboard_protocol(self):
        task = (self.preview / CHECKERS_PAGE).read_text()
        panel = task.split('id="leaderboard"', 1)[1].split('id="specification"', 1)[0]
        self.assertIn('original gameplay prompt at T = 0.3', re.sub('<[^>]+>', '', panel))
        self.assertNotIn('General capabilities', panel)
        self.assertNotIn('retention-format', panel)
        self.assertIn('GSM8K / IFEval', panel)
        self.assertIn('instructions and board format the checkpoint saw during training', task)
        self.assertIn('Sample at temperature 0.3 with top-p 1, top-k disabled', task)
        self.assertIn('Report the first 50-game match, including forfeits.', task)
        self.assertNotIn('same prompt for every submission', task)
        self.assertNotIn('temperature 0.45', task)
        rows = re.findall(r'<tr>(.*?)</tr>', panel.split('<tbody>')[1], re.S)
        self.assertEqual(len(rows), 4)
        for row, name, scores in zip(rows, ['Solution #001', 'Solution #003', 'Solution #002', 'Glimmer 1.5 baseline'],
                                     [['15','4','31'], ['4','4','42'], ['0','0','50'], ['—']*3]):
            self.assertIn(name, row)
            self.assertEqual(re.findall(r'<td class="score[^"]*">([^<]+)</td>',row), scores)
        self.assertIn('100% <span>/</span> 98.90%', rows[1])
        self.assertIn('100% <span>/</span> 98.85%', rows[2])
        self.assertIn('100% <span>/</span> 100%',rows[-1])
        self.assertIn('earlier 0/0/50 result predates this protocol',panel)

    def test_pilot_urls_records_and_author_credit(self):
        base = self.preview / 'tasks/games/checkers'
        html = (base/'index.html').read_text()
        for slug, number, credit, score in [
                ('human-baseline','001','Non-autonomous','15 / 4 / 31'),
                ('gemini-4-neon','002','Recipe by Gemini 4 Neon','0 / 0 / 50'),
                ('gpt-6-3-astra','003','Recipe by GPT-6.3 Astra','4 / 4 / 42')]:
            detail = (base/f'solutions/{slug}.html').read_text()
            self.assertIn(f'<h1>Solution #{number}</h1>', detail)
            self.assertIn(credit, html.split('</table>')[0])
            self.assertIn(credit, html.split('id="solutions"')[1])
            self.assertIn(score, detail)
            self.assertIn('by PostPostTrainBench',detail)
            self.assertIn('Leaderboard · W / D / L',detail)
            self.assertGreaterEqual(html.count(f'/solutions/{slug}.html'),2)
        self.assertNotIn('Each frontier LLM',html)
        self.assertNotIn('Teacher / baseline',html)
        self.assertIn('Glimmer 1.5 baseline', html.split('</table>')[0])
        self.assertNotIn('Glimmer 1.5 baseline',html.split('id="solutions"')[1])

    def test_reject_invalid_submissions(self):
        for fields, error in [
            ({'result': {'W': 1, 'D': 0, 'L': 50}}, '50 games'),
            ({'result': {'W': 1, 'D': None, 'L': 49}}, 'all result values'),
            ({'result': {'L': 50}}, 'expected result for W, D, L'),
            ({'retained': {'GSM8K': -1, 'IFEval': 90}}, 'nonnegative'),
            ({'task_version': 'unrelated'}, 'task_version'),
            ({'author': ''}, 'provide text for author'),
            ({'number': 0}, 'positive integer'),
            ({'result': 'not scores'}, 'JSON object'),
            ({'body': ' '}, 'Markdown write-up'),
        ]:
            with self.subTest(fields=fields):
                self.solution(**fields)
                self.check_build(error)

    def test_reject_unfinished_or_misplaced_files(self):
        self.write(SOLUTION, self.files[SOLUTION])
        self.check_build('rename the placeholder')
        (self.root / SOLUTION).unlink()
        self.write('content/research/example.md', self.files['content/research/my-article.md'])
        self.check_build('replace the template prompt')
        (self.root / 'content/research/example.md').unlink()
        self.write('content/solutions/example.md', 'Example')
        self.check_build('unexpected content path')


if __name__ == '__main__':
    unittest.main()
