import unittest

import text_unidecodez as z

default = z.Transliterator()


class ConversionTests(unittest.TestCase):
    def test_policies(self):
        text = "é\u0378😀ⓐ\ud800"
        for policy, result in [
            ("compat", "e[?][?] "),
            ("ignore", "e"),
            ("replace", "e<雪><雪><雪>"),
            ("preserve", "e\u0378😀\ud800"),
        ]:
            opts = {"errors": policy, "replacement": "<雪>"}
            converter = z.Transliterator(**opts)
            self.assertEqual(z.unidecode(txt=text, **opts), result)
            self.assertEqual(converter.length(text), len(result))
            encoded = result.encode("utf8", "surrogatepass")
            self.assertEqual(converter.bytes(text), encoded)
            out = bytearray(len(encoded))
            self.assertEqual(converter.into(text, out), len(out))
            self.assertEqual(out, encoded)
            self.assertEqual(z.unidecode_batch([text], **opts), [result])
        with self.assertRaises(z.UnidecodeError) as caught:
            z.unidecode(text, errors="strict")
        self.assertEqual(caught.exception.index, 1)
        self.assertEqual(z.unidecode("ⓐ", errors="strict"), "")
        with self.assertRaises(ValueError):
            z.unidecode("foo", errors="bad")

    def test_buffers(self):
        for text in ("", "a\0b", "北京", "😀", "Δ", "é" * 1000):
            expected = z.unidecode(text).encode()
            self.assertEqual(default.length(text), len(expected))
            self.assertEqual(default.bytes(text), expected)
            buf = bytearray(b"!" * (len(expected) + 2))
            self.assertEqual(default.into(text, memoryview(buf)[1:-1]), len(expected))
            self.assertEqual(buf, b"!" + expected + b"!")
        short = bytearray(b"abc")
        with self.assertRaises(BufferError):
            default.into("北京", short)
        self.assertEqual(short, b"abc")
        with self.assertRaises(BufferError):
            default.into("abc", b"abc")
        with self.assertRaises(BufferError):
            default.into("x", memoryview(short)[::2])
        with self.assertRaises(z.UnidecodeError):
            z.Transliterator(errors="strict").into("x😀", short)
        self.assertEqual(short, b"abc")

    def test_lookup_iter(self):
        self.assertEqual(default.lookup(0x5317), "Bei ")
        self.assertEqual(z.Transliterator(errors="replace").lookup("😀"), "?")
        with self.assertRaises(ValueError):
            default.lookup("ab")
        data = iter(["abc", "é", "😀"])
        it = z.Transliterator(errors="replace").iter(data)
        self.assertEqual(next(data), "abc")
        self.assertEqual(list(it), ["e", "?"])
        self.assertEqual(list(default.batches(["é", "北京", "😀"], 2)), [["e", "Bei Jing "], [""]])


class DictionaryTests(unittest.TestCase):
    def test_precedence(self):
        mapping = {
            "重": "A",
            "a": "a!",
            "😀": "face",
            "字": "",
            "重庆": "B",
            "重庆市": "C",
            "abc": "雪",
        }
        converter = z.Transliterator(mapping)
        mapping.clear()
        self.assertEqual(converter("重庆市重庆重😀字"), "CBAface")
        self.assertEqual(converter("abcab"), "雪a!b")
        self.assertEqual(converter.lookup("重"), "A")
        self.assertEqual(converter.batch(iter(["abc", "重庆"])), ["雪", "B"])
        self.assertEqual(converter.length("abc😀"), 5)
        self.assertEqual(converter.bytes("abc😀"), "雪face".encode())
        buf = bytearray(10)
        self.assertEqual(converter.into("abc😀", buf), 7)
        self.assertEqual(buf[:7], converter.bytes("abc😀"))
        self.assertEqual(z.unidecode("a😀"), "a")

    def test_validation_and_strict(self):
        with self.assertRaises(ValueError):
            z.Transliterator(dictionary={"": "bad"})
        with self.assertRaises(TypeError):
            z.Transliterator(dictionary=[])
        with self.assertRaises(TypeError):
            z.Transliterator(dictionary={"x": 42})
        strict = z.Transliterator(dictionary={"😀😀": "XX"}, errors="strict")
        self.assertEqual(strict("😀😀"), "XX")
        with self.assertRaises(z.UnidecodeError) as cm:
            strict("😀😀😀")
        self.assertEqual(cm.exception.index, 2)


class ParallelTests(unittest.TestCase):
    def test_workers(self):
        values = ["", "a\x00😀", "汉字", "a\ud800", "é" * 10000] + ["北京", "b", "c"] * 1500
        self.assertEqual(z.unidecode_batch(iter(values), workers=4), z.unidecode_batch(values))
        converter = z.Transliterator({"a": "雪", "北京": "Peking"}, errors="preserve")
        self.assertEqual(converter.batch(values, workers=3), converter.batch(values))
        self.assertEqual(z.unidecode_batch([], workers=2), [])
        self.assertEqual(z.unidecode_batch(["abc"], workers=2), ["abc"])
        with self.assertRaises(z.UnidecodeError):
            z.unidecode_batch(values, workers=2, errors="strict")
        with self.assertRaises(TypeError):
            z.unidecode_batch(["é", 1], workers=3)
        for invalid in (0, -1, True, 33):
            with self.assertRaises(ValueError):
                z.unidecode_batch([], workers=invalid)


class TextToolsTests(unittest.TestCase):
    def test_normalization(self):
        from unicodedata import normalize

        text = "ⓐé가e\u0301ﬃ"
        for form in ("NFC", "NFD", "NFKC", "NFKD"):
            expected = z.unidecode(normalize(form, text))
            self.assertEqual(z.unidecode(text, normalize=form), expected)
            self.assertEqual(
                z.unidecode_batch([text] * 4, normalize=form, workers=2), [expected] * 4
            )
        with self.assertRaises(ValueError):
            z.unidecode("a", normalize="invalid")

    def test_offsets(self):
        self.assertEqual(default.with_offsets(""), ("", []))
        self.assertEqual(
            default.with_offsets("A北京😀"), ("ABei Jing ", [(0, 1), (1, 5), (5, 10), (10, 10)])
        )
        self.assertEqual(
            z.Transliterator(normalize="NFKC").with_offsets("e\u0301ﬃ"),
            ("effi", [(0, 1), (0, 1), (1, 4)]),
        )
        self.assertEqual(z.Transliterator(normalize="NFC").with_offsets("가"), ("ga", [(0, 2)] * 2))
        t = z.Transliterator(
            dictionary={"重庆": "CQ", "é": "雪"}, normalize="NFC", errors="preserve"
        )
        self.assertEqual(
            t.with_offsets("重庆e\u0301😀"), ("CQ雪😀", [(0, 2)] * 2 + [(2, 3)] * 2 + [(3, 4)])
        )
        self.assertEqual(t.with_offsets("e\u0301"), ("雪", [(0, 1)] * 2))

    def test_slug(self):
        self.assertEqual(z.slugify("  Café 北京! 😀"), "cafe-bei-jing")
        self.assertEqual(
            z.slugify("A&B 中文", separator="__", lowercase=False, max_length=4), "A__B"
        )
        self.assertEqual(z.slugify("A&B", separator="__", max_length=3), "a")
        self.assertEqual(z.slugify("A&B", separator=""), "ab")
        self.assertEqual(z.slugify("hello", max_length=0), "")
        self.assertEqual(z.Transliterator(dictionary={"北京": "Peking"}).slugify("北京!"), "peking")


class ContractTests(unittest.TestCase):
    def test_signatures(self):
        import inspect

        self.assertEqual(z.__version__, "2.0.1")
        self.assertTrue(all(hasattr(z, name) for name in z.__all__))
        for func, first in ((z.unidecode, "txt"), (z.unidecode_batch, "texts")):
            params = inspect.signature(func).parameters
            self.assertEqual(next(iter(params)), first)
            self.assertEqual(params["errors"].default, "compat")
            self.assertEqual(params["replacement"].default, "?")
            self.assertIsNone(params["normalize"].default)
            self.assertEqual(params["errors"].kind, inspect.Parameter.KEYWORD_ONLY)

    def test_mixed_codepoints(self):
        import random

        rng = random.Random(313)
        alphabet = "abcde\0\t北京ßπ한\ud800\udfff\u0378ⓐ😀雨\u0301"
        texts = ["".join(rng.choices(alphabet, k=n)) for n in range(80)]
        for errors in ("compat", "replace", "ignore", "preserve"):
            opts = {"errors": errors, "replacement": "??雪"}
            converter = z.Transliterator(**opts)
            expected = [z.unidecode(s, **opts) for s in texts]
            self.assertEqual(list(converter.iter(texts)), expected)
            self.assertEqual(z.unidecode_batch(texts, workers=4, **opts), expected)
            for s, result in zip(texts, expected, strict=True):
                self.assertEqual(converter.length(s), len(result))
                value, offsets = converter.with_offsets(s)
                self.assertEqual(value, result)
                self.assertEqual(len(offsets), len(s))
                self.assertEqual([value[a:b] for a, b in offsets], [converter.lookup(c) for c in s])
                buf = bytearray(len(s) * 16)
                n = converter.into(s, buf)
                self.assertEqual(buf[:n], value.encode("utf-8", "surrogatepass"))

    def test_shared_dictionary(self):
        from concurrent.futures import ThreadPoolExecutor

        translator = z.Transliterator({"😀": "!", "北京": "BJ"}, normalize="NFC")
        text = "北京e\u0301😀" * 4096
        expected = "BJe!" * 4096
        with ThreadPoolExecutor(max_workers=4) as pool:
            for value in pool.map(translator, [text] * 16):
                self.assertEqual(value, expected)
        self.assertEqual(translator.batch([text] * 8, workers=4), [expected] * 8)

    def test_validation(self):
        with self.assertRaises(ValueError):
            z.slugify("text", separator="雪")
        with self.assertRaises(ValueError):
            default.batches([], batch_size=0)
        with self.assertRaises(ValueError):
            default.lookup(0x110000)
        with self.assertRaises(TypeError):
            default.iter("abc")
        with self.assertRaises(TypeError):
            z.unidecode("foo", replacement=123)
        with self.assertRaises(z.UnidecodeError):
            z.Transliterator(errors="strict").length("\U0010ffff")
