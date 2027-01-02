import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'))
from mcgen import render
from mcgen.grid import Grid


class PreviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def draw(self, state, eye, target, **kw):
        grid = Grid(1, 1, 2).put(0, 0, 0, state)
        grid.put(0, 0, 1, 'red_concrete')
        out = self.root / 'view.png'
        self.assertEqual(render.render_perspective(grid, out, eye=eye, target=target,
                         width=41, height=41, **kw), out)
        with Image.open(out) as img:
            self.assertEqual(img.size, (41, 41))
            return np.array(img)

    def test_partial_blocks(self):
        def seen(state, x=.5, y=.75):
            pixel = self.draw(state, (x, y, -1), (x, y, 0))[20, 20]
            return pixel[1] > 60  # red wall visible through the empty half
        self.assertFalse(seen('oak_slab[type=bottom]'))
        self.assertTrue(seen('oak_slab[type=top]'))
        self.assertTrue(seen('oak_slab[type=double]'))
        self.assertFalse(seen('oak_stairs[facing=east]', x=.25))
        self.assertTrue(seen('oak_stairs[facing=west]', x=.25))
        self.assertTrue(seen('oak_door[facing=north,open=false]'))
        self.assertFalse(seen('oak_door[facing=north,open=true]'))
        self.assertTrue(seen('oak_door[facing=north,open=true,hinge=left]', x=.1))

    def test_glass_composited_once(self):
        args = ('glass', (.5, .5, -1), (.5, .5, 0))
        view = self.draw(*args, step=.01)
        np.testing.assert_array_equal(view, self.draw(*args, step=2))
        expected = (.45 * np.array([191, 225, 232]) + .55 * np.array([142, 33, 33])) * .89
        np.testing.assert_allclose(view[20, 20], expected, atol=.51)

    def test_face_and_edges(self):
        # Project the silhouette through a pixel centre, not between pixels.
        view = self.draw('stone', (.5, .5, -1.045), (.5, .5, 0))
        self.assertTrue(np.all(view[7:34, 7:34] == 112))
        self.assertTrue(np.any((view[20, :, 2] > 112) & (view[20, :, 2] < 240)))
        top = self.draw('stone', (.5, 3, .5), (.5, 0, .5))
        self.assertEqual(top[20, 20, 0], 126)

    def test_contact_sheet(self):
        paths = [self.root / f'{i}.png' for i in range(8)]
        for i, path in enumerate(paths):
            Image.new('RGB', (400, 200), (10 * i, 40, 80)).save(path)
        originals = [path.read_bytes() for path in paths]
        out = self.root / 'nested' / 'sheet.png'
        for n in range(4, 9):
            self.assertEqual(render.contact_sheet(paths[:n], out, width=320), out)
            with Image.open(out) as img:
                self.assertEqual(img.width, 320)
                self.assertLess(img.height, 180)
                for row, group in enumerate((paths[:(n+1)//2], paths[(n+1)//2:n])):
                    for col, path in enumerate(group):
                        x = int(320 * (col + .5) / len(group))
                        self.assertEqual(img.getpixel((x, int(img.height * (.25 + .5 * row))))[0],
                                         paths.index(path) * 10)
        with self.assertRaises(ValueError):
            render.contact_sheet(paths, paths[0])
        self.assertEqual(originals, [path.read_bytes() for path in paths])


if __name__ == '__main__':
    unittest.main()
