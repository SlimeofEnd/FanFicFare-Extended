# -*- coding: utf-8 -*-

import pytest

from fanficfare import adapters, configurable


COMMUNITY_ADAPTER_EXAMPLES = [
    ("www.fanmtl.com", "https://www.fanmtl.com/novel/i-can-copy-talents.html"),
    ("www.fanmtl.com", "https://fanmtl.com/novel/i-can-copy-talents.html"),
    ("www.wuxiaspot.com", "https://www.wuxiaspot.com/novel/top-talent-game-upgrade.html"),
    ("www.wuxiaspot.com", "https://wuxiaspot.com/novel/top-talent-game-upgrade.html"),
    ("readnovelfull.com", "https://readnovelfull.com/world-defying-dan-god-v1.html"),
    ("readnovelfull.com", "https://www.readnovelfull.com/world-defying-dan-god-v1.html"),
    ("novgo.net", "https://novgo.net/true-martial-world.html"),
    ("mtlverse.com", "https://mtlverse.com/story/douluo-wuhun-ten-halls-of-hell-i-am-the-yin-emperor/"),
    ("www.gutenberg.org", "https://www.gutenberg.org/ebooks/1342"),
    ("www.gutenberg.org", "https://gutenberg.org/ebooks/1342"),
    ("www.sonicmtl.com", "https://www.sonicmtl.com/novel/complete-martial-arts-attributes/"),
    ("www.sonicmtl.com", "https://sonicmtl.com/novel/complete-martial-arts-attributes/"),
    ("novelrare.com", "https://novelrare.com/novel/holistic-fantasy/"),
    ("kolnovel.com", "https://kolnovel.com/series/bastard/"),
    ("lightnovelstranslations.com", "https://lightnovelstranslations.com/novel/the-summoner-is-going-2/"),
    ("rewayat.club", "https://rewayat.club/novel/extras-path-to-demon-king"),
    ("www.inkitt.com", "https://www.inkitt.com/stories/1700726"),
    ("www.inkitt.com", "https://inkitt.com/stories/romance/1700726"),
    ("wtr-lab.com", "https://wtr-lab.com/en/novel/129863/soul-land-continent-transmigration-wang-sheng-becomes-a-god-starting-from-zhan-hu"),
    ("www.wuxiabox.com", "https://www.wuxiabox.com/novel/scoring-the-sacred-body-of-the-ancients-from-the-get-go.html"),
    ("www.wuxiabox.com", "https://wuxiabox.com/novel/scoring-the-sacred-body-of-the-ancients-from-the-get-go.html"),
    ("novelphoenix.com", "https://novelphoenix.com/novel/perfecting-a-cultivation-technique-every-day"),
    ("novelxo.online", "https://novelxo.online/book/the-dragon-kings-forbidden-witch"),
    ("novelping.com", "https://novelping.com/book/severing-ties-the-sect-regrets-my-departure"),
    ("wuxia.click", "https://wuxia.click/novel/my-vampire-system"),
    ("www.baka-tsuki.org", "https://www.baka-tsuki.org/project/index.php?title=.Hack//Epitaph_of_Twilight"),
]


@pytest.mark.parametrize("expected_section,url", COMMUNITY_ADAPTER_EXAMPLES)
def test_community_adapter_registration_and_url_validation(expected_section, url):
    sections = adapters.getConfigSectionsFor(url)
    assert expected_section in sections

    cfg = configurable.Configuration(sections, "EPUB", lightweight=True)
    adapter = adapters.getAdapter(cfg, url)
    assert adapter.getConfigSection() == expected_section
    assert adapter.validateURL()


def test_community_adapter_example_urls_match():
    domains = {
        "www.fanmtl.com",
        "www.wuxiaspot.com",
        "readnovelfull.com",
        "novgo.net",
        "mtlverse.com",
        "www.gutenberg.org",
        "www.sonicmtl.com",
        "novelrare.com",
        "kolnovel.com",
        "lightnovelstranslations.com",
        "rewayat.club",
        "www.inkitt.com",
        "wtr-lab.com",
        "www.wuxiabox.com",
        "novelphoenix.com",
        "novelxo.online",
        "novelping.com",
        "wuxia.click",
        "www.baka-tsuki.org",
    }
    examples = dict(adapters.getSiteExamples())
    for domain in domains:
        assert domain in examples
        for example_url in examples[domain]:
            sections = adapters.getConfigSectionsFor(example_url)
            cfg = configurable.Configuration(sections, "EPUB", lightweight=True)
            adapter = adapters.getAdapter(cfg, example_url)
            assert adapter.validateURL()
