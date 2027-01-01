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
SOLUTION = CHECKERS + '/solutions/my-solution.json'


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

    def solution(self, **fields):
        data = json.loads(fill(self.files[SOLUTION]))
        data.update(name='Example run', evidence='https://example.org/evaluation')
        data.update(fields)
        self.write(SOLUTION.replace('my-solution', 'example-run'), json.dumps(data))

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
        solution = json.loads(self.files[SOLUTION])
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
        new_solution = json.loads(extra.files[SOLUTION.replace('checkers', 'example-task')])
        self.assertEqual(new_solution['task_version'], '0.7')
        self.assertEqual(new_solution['result'], {'Points': None})
        self.assertEqual(new_solution['retained'], {'Math': None})
        task_page = (self.site / CHECKERS_PAGE).read_text()
        self.assertIn('Example study', task_page)
        self.assertIn('Example run', task_page.split('</table>')[0])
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

    def test_unscored_solution_stays_off_leaderboard(self):
        self.solution()
        self.check_build()
        task_page = (self.site / CHECKERS_PAGE).read_text()
        self.assertNotIn('Example run', task_page.split('</table>')[0])
        self.assertIn('Example run', task_page.split('id="solutions"')[1])
        self.assertIn('Unverified', (self.site / 'tasks/games/checkers/solutions/example-run.html').read_text())

    def test_reject_invalid_submissions(self):
        for fields, error in [
            ({'result': {'W': 1, 'D': 0, 'L': 50}}, '50 games'),
            ({'result': {'W': 1, 'D': None, 'L': 49}}, 'all result values'),
            ({'result': {'L': 50}}, 'expected result for W, D, L'),
            ({'retained': {'GSM8K': -1, 'IFEval': 90}}, 'nonnegative'),
            ({'task_version': 'unrelated'}, 'task_version'),
            ({'method': ''}, 'provide text for method'),
            ({'evidence': 'javascript:alert(1)'}, 'HTTPS link'),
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
        self.write('content/solutions/example.json', '{}')
        self.check_build('unexpected content path')


if __name__ == '__main__':
    unittest.main()
