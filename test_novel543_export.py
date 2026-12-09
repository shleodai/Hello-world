import unittest

from novel543_export import BOOK_URL, download_chapter, make_txt, parse_catalog, parse_page


class ExportTests(unittest.TestCase):
    def test_catalog_checks_missing_chapters(self):
        html = '<div class="chaplist"><ul class="all"><li><a href="/1227102491/8096_199.html">第200章 标题</a></li></ul></div>'
        with self.assertRaisesRegex(ValueError, "缺少"):
            parse_catalog(html, BOOK_URL + "dir", 200, 201)

    def test_pagination_and_cleaning(self):
        first = '<div class="chapter-content"><h1>201.測試 (1/2)</h1><div class="content"><p>繁體第一段</p><div class="adBlock">广告</div></div></div><a href="8096_200_2.html">下一页</a>'
        second = '<div class="chapter-content"><h1>201.測試 (2/2)</h1><div class="content"><p>繁體第二段</p></div></div><a href="8096_201.html">下一章</a>'
        pages = {BOOK_URL + "8096_200.html": first, BOOK_URL + "8096_200_2.html": second}
        chapter = parse_catalog('<div class="chaplist"><ul class="all"><li><a href="8096_200.html">201.測試</a></li></ul></div>', BOOK_URL + "dir", 201, 201)[0]
        paragraphs = download_chapter(pages.__getitem__, chapter)
        self.assertEqual(paragraphs, ["繁體第一段", "繁體第二段"])
        txt = make_txt("測試書", "作者", [(chapter, paragraphs)])
        self.assertIn("测试书", txt)
        self.assertIn("　　繁体第一段", txt)
        self.assertNotIn("广告", txt)

    def test_missing_content_fails(self):
        with self.assertRaisesRegex(ValueError, "正文容器"):
            parse_page("<html>challenge</html>", BOOK_URL + "8096_200.html")


if __name__ == "__main__":
    unittest.main()
