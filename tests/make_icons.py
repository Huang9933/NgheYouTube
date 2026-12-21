"""Draw the Nghe YouTube icon (gradient square, white play + sound waves)."""
import math, sys, cairocffi as cairo

def draw(size, path, rounded=True):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(s)
    k = size / 100.0
    c.scale(k, k)
    r = 22 if rounded else 0
    c.new_path()
    if r:
        c.arc(100 - r, r, r, -math.pi / 2, 0); c.arc(100 - r, 100 - r, r, 0, math.pi / 2)
        c.arc(r, 100 - r, r, math.pi / 2, math.pi); c.arc(r, r, r, math.pi, 1.5 * math.pi)
        c.close_path()
    else:
        c.rectangle(0, 0, 100, 100)
    g = cairo.LinearGradient(0, 0, 100, 100)
    g.add_color_stop_rgb(0, 1.0, 0.478, 0.271)   # #ff7a45
    g.add_color_stop_rgb(1, 0.910, 0.227, 0.431)  # #e83a6e
    c.set_source(g); c.fill()
    # play triangle (rounded joins)
    c.set_source_rgb(1, 1, 1)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(7)
    c.move_to(30, 31); c.line_to(30, 69); c.line_to(60, 50); c.close_path()
    c.fill_preserve(); c.stroke()
    # sound waves
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(5.5)
    for rad in (13, 23):
        c.new_sub_path(); c.arc(58, 50, rad, -0.62, 0.62); c.stroke()
    s.write_to_png(path)

out = sys.argv[1]
draw(512, out + '/icon-512.png')
draw(192, out + '/icon-192.png')
draw(180, out + '/apple-touch-icon.png', rounded=False)
if len(sys.argv) > 2:
    draw(1024, sys.argv[2], rounded=False)
