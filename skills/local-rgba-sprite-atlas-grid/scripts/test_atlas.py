import hashlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from PIL import Image, PngImagePlugin
import atlas as a


def manifest(tiles=("a.png", "b.png", "c.png"), **changes):
    obj = {"tiles":list(tiles),"tile_width":2,"tile_height":2,"columns":2,"gutter":1}
    obj.update(changes)
    return json.dumps(obj).encode()


class Atlas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.colors = [(200,30,4,0),(9,2,1,255),(80,4,3,1)]
        for name, color in zip(("a.png","b.png","c.png"), self.colors):
            Image.new("RGBA",(2,2),color).save(self.root/name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_tile_pixels_and_coordinates(self):
        output, receipt = a.assemble(self.root, manifest())
        self.assertEqual(receipt["size"],[7,7])
        self.assertEqual([r["rect"] for r in receipt["tiles"]],[[1,1,3,3],[4,1,6,3],[1,4,3,6]])
        self.assertEqual(receipt["output_sha256"],hashlib.sha256(output).hexdigest())
        with Image.open(io.BytesIO(output)) as result:
            for r,color in zip(receipt["tiles"],self.colors):
                self.assertEqual(set(result.crop(r["rect"]).getdata()),{color})
            self.assertEqual(result.getpixel((0,0)),(0,0,0,0))
            self.assertEqual(result.getpixel((3,2)),(0,0,0,0))
            self.assertEqual(result.getpixel((4,4)),(0,0,0,0))

    def test_zero_gutter(self):
        output,r = a.assemble(self.root, manifest(gutter=0))
        self.assertEqual(r["size"],[4,4])
        self.assertEqual(r["tiles"][1]["rect"],[2,0,4,2])

    def test_invalid_manifest(self):
        for m in [manifest(tiles=("a.png","a.png")), manifest(tiles=("../x.png",)), manifest(columns=True), manifest(tile_width=1024,tile_height=1024,gutter=1), manifest(gutter=-1)]:
            with self.assertRaises(ValueError):
                a.assemble(self.root,m)

    def test_reject_wrong_dimensions_and_mode(self):
        Image.new("RGB",(2,2)).save(self.root/"b.png")
        with self.assertRaises(ValueError):
            a.assemble(self.root,manifest())
        Image.new("RGBA",(3,2)).save(self.root/"b.png")
        with self.assertRaises(ValueError):
            a.assemble(self.root,manifest())

    def test_reject_color_metadata_and_apng(self):
        info=PngImagePlugin.PngInfo()
        info.add(b"sRGB",b"\0")
        Image.new("RGBA",(2,2)).save(self.root/"a.png",pnginfo=info)
        with self.assertRaises(ValueError):
            a.assemble(self.root,manifest())
        first=Image.new("RGBA",(2,2),(1,2,3,255))
        second=Image.new("RGBA",(2,2),(3,2,1,255))
        first.save(self.root/"a.png",save_all=True,append_images=[second],duration=100,loop=0)
        with self.assertRaises(ValueError):
            a.assemble(self.root,manifest())

    def test_cli_and_symlink_failure(self):
        cmd=[sys.executable,"-B",a.__file__,"--root",str(self.root)]
        result=subprocess.run(cmd,input=manifest(),capture_output=True)
        self.assertEqual(result.returncode,0)
        self.assertEqual(json.loads(result.stderr)["size"],[7,7])
        (self.root/"link.png").symlink_to(self.root/"a.png")
        bad=subprocess.run(cmd,input=manifest(tiles=("link.png","b.png")),capture_output=True)
        self.assertEqual((bad.returncode,bad.stdout),(2,b""))


if __name__ == "__main__":
    unittest.main()
