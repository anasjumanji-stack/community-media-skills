import hashlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from PIL import Image, PngImagePlugin
import premultiply as p


def png(values):
    im = Image.new("RGBA",(len(values),1))
    im.putdata(values)
    stream=io.BytesIO();im.save(stream,"PNG")
    return stream.getvalue()


class Premultiply(unittest.TestCase):
    def test_known_alpha_and_rounding(self):
        raw=png([(255,100,1,0),(255,100,1,128),(10,20,30,255),(255,254,127,1)])
        result, receipt=p.premultiply(raw)
        self.assertEqual(result,bytes([0,0,0,0,128,50,1,128,10,20,30,255,1,1,0,1]))
        self.assertEqual((receipt["width"],receipt["stride_bytes"],receipt["byte_count"]),(4,16,16))
        self.assertEqual(receipt["output_sha256"],hashlib.sha256(result).hexdigest())

    def test_full_alpha_range(self):
        raw=png([(255,127,5,a) for a in range(256)])
        result,_=p.premultiply(raw)
        self.assertEqual(result[3::4],bytes(range(256)))
        self.assertEqual(result[0::4],bytes(range(256)))
        for i in range(256):
            self.assertLessEqual(abs(result[i*4+1]*255-127*i),127)

    def test_invalid_native_header(self):
        raw=bytearray(png([(1,2,3,4)]))
        raw[24]=16
        with self.assertRaises(ValueError):p.premultiply(bytes(raw))
        with self.assertRaises(ValueError):p.premultiply(b"not png")

    def test_reject_profile_and_animation(self):
        im=Image.new("RGBA",(2,2),(1,2,3,255))
        info=PngImagePlugin.PngInfo();info.add(b"sRGB",b"\0")
        stream=io.BytesIO();im.save(stream,"PNG",pnginfo=info)
        with self.assertRaises(ValueError):p.premultiply(stream.getvalue())
        stream=io.BytesIO();im.save(stream,"PNG",save_all=True,append_images=[Image.new("RGBA",(2,2),(4,3,2,255))],duration=100,loop=0)
        with self.assertRaises(ValueError):p.premultiply(stream.getvalue())

    def test_row_major_native_size(self):
        im=Image.new("RGBA",(2,2))
        im.putdata([(1,2,3,255),(4,5,6,255),(7,8,9,255),(10,11,12,255)])
        stream=io.BytesIO();im.save(stream,"PNG")
        result,receipt=p.premultiply(stream.getvalue())
        self.assertEqual(result,im.tobytes())
        self.assertEqual((receipt["width"],receipt["height"],receipt["stride_bytes"]),(2,2,8))

    def test_cli_and_symlink_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);raw=png([(255,4,5,128)]);(root/"a.png").write_bytes(raw)
            argv=[sys.executable,"-B",p.__file__,"--root",folder,"--image","a.png","--input-alpha","straight","--arithmetic","encoded-channel"]
            result=subprocess.run(argv,capture_output=True)
            self.assertEqual((result.returncode,result.stdout),(0,bytes([128,2,3,128])))
            self.assertEqual(json.loads(result.stderr)["source_sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual((root/"a.png").read_bytes(),raw)
            (root/"link.png").symlink_to(root/"a.png");argv[argv.index("a.png")]="link.png"
            bad=subprocess.run(argv,capture_output=True)
            self.assertEqual((bad.returncode,bad.stdout),(2,b""))


if __name__ == "__main__":
    unittest.main()
