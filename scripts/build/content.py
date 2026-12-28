from importlib import util
from my_auto_card import insert_autocard
from my_mathjax import mathjax
from shortform_render import render_short_content
import json
import os
import re

def generate_content(data, index, content_dir="content/"):
    content = get_content(data, index, content_dir)
    if data.get("Template") in {"tweet.temp", "tweets.temp"}:
        return content
    if not data.get("skip_post_processing"):
        content = generate_footers(content)
        content = insert_autocard(content)
        content = mathjax(content)
    return content

def get_content(data, index, content_dir):
    path = data["Content"]
    ext = os.path.splitext(path)[1]
    if ext==".py":
        name = path[path.rfind("/")+1:path.rfind(".")]
        if path.rfind("/")!=-1:
            dire = content_dir + path[:path.rfind("/")]
        else:
            dire = content_dir
        spec = util.spec_from_file_location(name, os.path.join(dire, name + '.py'))
        mod = util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.generate(data, index)
    else:
        with open(os.path.join(content_dir, path)) as c:
            if ext==".md":
                raw_content = c.read()
                if data.get("Template") == "tweet.temp":
                    return render_short_content(raw_content, data)
                return md2html(raw_content)
            else:
                return c.read()


def wrap(t, c, a=None):
    if a:
        return '<'+t+' '+a+'>'+c+'</'+t+'>'
    else:
        return '<'+t+'>'+c+'</'+t+'>'

def replacelinks(line):
    while line.find('](') != -1:
        nex = line.find('](')
        ope = line.rfind('[', 0, nex)
        clos = line.find(')', nex)
        if clos==-1 or ope==-1:
            break
        text=line[ope+1:nex]
        link=line[nex+2:clos]
        if len(link)>0 and link[0]=='/':
            attr='href=%s'%link
        else:
            attr='href=%s target=_blank'%link
        htmllink = wrap('a', text, attr)
        line = line[:ope]+htmllink+line[clos+1:]
    return line

def replaceinlinecode(line):
    at = 0
    while line.find('`', at) != -1:
        ope = line.find('`', at)
        clos = line.find('`', ope+1)
        if clos==-1:
            break
        text=line[ope+1:clos]
        text = wrap('code', text, a='class="inline"')
        line = line[:ope]+text+line[clos+1:]
        at = ope + len(text)
    return line

# Skip code, MathJax expressions and HTML tags (including link attributes).
EMPHASIS_TOKEN = re.compile(
    r"""<code\b[^>]*>.*?</code>|\\\(.*?\\\)|\\\[.*?\\\]"""
    r"""|</?[a-zA-Z](?:[^>"']|"[^"]*"|'[^']*')*>"""
    r"""|\\[*_]|[*]+|_+"""
)


def replace_emphasis(line):
    if '*' not in line and '_' not in line:
        return line

    parts = []
    openers = []
    start = 0
    for match in EMPHASIS_TOKEN.finditer(line):
        marker = match.group()
        if marker.startswith(('\\*', '\\_')):
            parts.extend([line[start:match.start()], marker[1]])
            start = match.end()
            continue
        if marker[0] not in '*_':
            continue

        before = line[match.start() - 1] if match.start() else ' '
        after = line[match.end():match.end() + 1] or ' '
        if before.isalnum() and after.isalnum():
            continue

        parts.append(line[start:match.start()])
        start = match.end()
        # Leave opening markers literal until a matching closer appears.
        while marker and not before.isspace() and openers:
            index = openers[-1]
            opening = parts[index]
            if opening[0] != marker[0]:
                break
            size = min(2, len(opening), len(marker))
            tag = 'strong' if size == 2 else 'em'
            parts[index] = opening[:-size]
            parts[index + 1] = f'<{tag}>' + parts[index + 1]
            parts.append(f'</{tag}>')
            marker = marker[size:]
            if size == len(opening):
                openers.pop()
        if marker and not after.isspace():
            openers.append(len(parts))
            # A run like *** can open two nested tags at the same position.
            parts.extend([marker, ''])
        elif marker:
            parts.append(marker)
    parts.append(line[start:])
    return ''.join(parts)


def replaceInlineFeatures(line):
    line = replaceinlinecode(line)
    line = replacelinks(line)
    return replace_emphasis(line)

def render_quote(lines):
    attribution = None
    quote_lines = lines[:]
    if quote_lines and quote_lines[-1].lstrip().startswith("-"):
        attribution = quote_lines.pop().lstrip()[1:].strip()
        while quote_lines and quote_lines[-1].strip() == "<br>":
            quote_lines.pop()

    rendered = '<blockquote class="quote epigraph">'
    for line in quote_lines:
        line = line.strip()
        if line == "<br>":
            rendered += "<br>"
        elif line:
            rendered += wrap('p', replaceInlineFeatures(line))
    if attribution:
        rendered += wrap('p', replaceInlineFeatures(attribution), a='class="quote-attribution"')
    rendered += '</blockquote>'
    return rendered

# TODO: paragraphs should require a blank line
# TODO: paragraphs in blockquotes
# TODO: automatically make index
def md2html(content):
    ans = ""
    lines = content.split('\n')
    quotemode=False
    quote_lines = []
    codemode=False
    list_depth = []
    for line in lines:
        if codemode:
            if line.strip() == '```':
                codemode = False
                ans += '</code></pre>\n'
            else:
                ans += line + '\n'
            continue
        if line.startswith('<') or line.startswith("[b["):
            ans+=replaceInlineFeatures(line)+'\n'
            continue
        tokens = line.split()
        if len(list_depth)>0 and (len(tokens)==0 or tokens[0] not in {'-', '*', '+'}):
            for _ in list_depth:
                ans+= '</ul>'
            list_depth = []
        if quotemode and (len(tokens)==0 or tokens[0]!='>'):
            quotemode=False
            ans += render_quote(quote_lines)
            quote_lines = []
        if len(tokens)==0:
            continue
        depth = len(tokens[0])
        if tokens[0] == '#'*depth:
            header = line.strip()[depth:].strip()
            headerId = header.lower().replace(" ","_") # A title can end with a footnote. I don't want that in the id.
            ans += wrap('h'+str(depth), replaceInlineFeatures(header), a='id="'+ headerId +'"')
        elif tokens[0][:2] == '![':
            tokens = re.split(r"\[|\]|\!|\(|\)|\"|'", line)
            tokens = [t for t in tokens if len(t)>0]
            source = tokens[1].rstrip()
            alt = tokens[0]
            if len(tokens)>2:
                title = tokens[2]
            else:
                title = alt
            ans += wrap('p', '<img src="%s" alt="%s" title="%s"/>'%(source, alt, title))
        elif tokens[0] == '```':
            codemode = True
            ans += '<pre><code>'
        elif tokens[0] == '>':
            if not quotemode:
                quotemode=True
            quote_lines.append(line[1:].strip())
        elif tokens[0] in {'-', '*', '+'}:
            cur_depth = len(line) - len(line.lstrip())
            if len(list_depth) == 0:
                ans+= '<ul>'
                list_depth += [cur_depth]
            elif list_depth[-1] > cur_depth:
                while list_depth[-1] > cur_depth:
                    list_depth = list_depth[:-1]
                    ans += '</ul>'
            elif list_depth[-1] < cur_depth:
                list_depth += [cur_depth]
                ans += '<ul>'
            ans+=wrap('li',replaceInlineFeatures(line.strip()[1:].strip()))+'\n'
        else:
            ans+=wrap('p',replaceInlineFeatures(line))+'\n'
    if quotemode:
        ans += render_quote(quote_lines)
    return ans


# Find tags of form [[content]] and put the content on the bottom with hyperlinks
def generate_footers(content):
    i = 1
    if "[[" in content:
        content += "<div style='border-bottom:1px Black solid;'></div>"
    while "[[" in content:
        start = content.find("[[")
        end = content.find("]]", start+1)
        footer = content[start+2:end]
        content = content[:start] + "<a id='anchor_%d' href='#footer_%d'>[%d]</a>"%(i,i,i) + content[end+2:] + "<p><a id='footer_%d' href='#anchor_%d'>[%d]</a> %s</p>"%(i,i,i,footer)
        i+=1
    return content

# Legacy gh ci comment system
def generate_comments(data, index, comment_dir="comments/"):
    return get_comments(data["comment_path"])

def get_comments(comment_dir, depth=0):
    comm = ""
    if not os.path.isdir(comment_dir):
        try:
            os.mkdir(comment_dir)
        except:
            return ""
    if not os.path.isdir(comment_dir):
        return comm
    for f1 in os.listdir(comment_dir):
        f = os.path.join(comment_dir, f1)
        if os.path.isfile(f):
            with open(f) as c:
                comm += render_comment(f, depth)
            end = f.index('.')
            if os.path.isdir(f[:end]):
                comm += get_comments(f[:end], depth+1)
    return comm

def render_comment(f, depth):
    with open(f) as data:
        comment = json.load(data)
        rendered_comment = '<div class="comment" style="margin-left:%dpx;">'%(50*depth)
        for line in comment["Body"].split("\n"):
            rendered_comment += "<p>" + line + "</p>"
        rendered_comment += "<p>" + comment["Author"] + "</p>"
        rendered_comment += "</div>"
        return rendered_comment
