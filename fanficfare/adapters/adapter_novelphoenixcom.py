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

from .base_novelxo_adapter import BaseNovelXOAdapter


def getClass():
    return NovelPhoenixComAdapter


class NovelPhoenixComAdapter(BaseNovelXOAdapter):
    STORY_PATH_PREFIX = "novel"

    @staticmethod
    def getSiteDomain():
        return "novelphoenix.com"

    def __init__(self, configuration, url):
        super(NovelPhoenixComAdapter, self).__init__(configuration, url)
        self.story.setMetadata("siteabbrev", "nvphx")
