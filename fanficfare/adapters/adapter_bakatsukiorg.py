# -*- coding: utf-8 -*-

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import logging
import re
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from .base_adapter import BaseSiteAdapter
from ..htmlcleanup import stripHTML

logger = logging.getLogger(__name__)


def getClass():
    return BakaTsukiOrgAdapter


class BakaTsukiOrgAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "www.baka-tsuki.org"

    @classmethod
    def getAcceptDomains(cls):
        return ["baka-tsuki.org", "www.baka-tsuki.org"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://www.baka-tsuki.org/project/index.php?title=.Hack//Epitaph_of_Twilight"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?baka-tsuki\.org/project/index\.php\?title=(?P<story_id>[^&#]+)"

    def __init__(self, configuration, url):
        super(BakaTsukiOrgAdapter, self).__init__(configuration, url)
        qs = parse_qs(urlparse(url).query)
        raw_title = qs.get("title", [""])[0]
        self._page_title = unquote(raw_title)
        self.story.setMetadata("storyId", self._page_title)
        self._setURL(f"https://{self.getSiteDomain()}/project/index.php?title={raw_title}")
        self.story.setMetadata("siteabbrev", "bktsk")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        heading = soup.select_one("h1#firstHeading")
        title = stripHTML(heading).strip() if heading else self._page_title.replace("_", " ")
        self.story.setMetadata("title", title)

        self.story.addToList("author", "Baka-Tsuki Contributors")
        self.story.addToList("authorId", "baka-tsuki")
        self.story.addToList("authorUrl", self.url)

        content = soup.select_one("#mw-content-text .mw-parser-output") or soup.select_one("#mw-content-text")
        if content:
            cover_img = content.select_one(".thumbimage, img")
            if cover_img and cover_img.get("src"):
                self.setCoverImage(self.url, urljoin(self.url, cover_img["src"]))

            # First substantive paragraph as description
            for p in content.find_all("p", recursive=False):
                txt = stripHTML(p).strip()
                if len(txt) > 40:
                    self.setDescription(self.url, p)
                    break

            prefix = f"title={self._page_title}:"
            skip_words = ("action=edit", "redlink=1", "Registration", "Illustration", "Guidelines", "Updates")
            seen = set()
            for a in content.select("a[href]"):
                href = a["href"]
                if prefix not in href:
                    continue
                if any(w in href for w in skip_words):
                    continue
                chap_url = urljoin(self.url, href.split("#", 1)[0])
                if chap_url in seen:
                    continue
                seen.add(chap_url)
                chap_title = stripHTML(a).strip()
                if not chap_title or chap_title.lower() in ("full text", "read", "link"):
                    chap_title = unquote(chap_url.split(prefix, 1)[-1]).replace("_", " ")
                self.add_chapter(chap_title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one("#mw-content-text .mw-parser-output") or soup.select_one("#mw-content-text")
        if not content:
            return ""

        for tag in content.select(
            "script, style, #toc, .toc, .mw-editsection, .navbox, .printfooter, .catlinks, table.wikitable"
        ):
            tag.decompose()

        return self.utf8FromSoup(url, content)
