import argparse
import runpy
import sys


def main():
    if sys.argv[1:2] == ['--carkit']:       # the packaged app has no Python beside it: it runs carkit itself
        import os
        from .jobs import CARKIT
        from .settings import own_libraries_only
        env = own_libraries_only(dict(os.environ))
        os.environ.clear(); os.environ.update(env)
        sys.argv = [str(CARKIT), *sys.argv[2:]]
        runpy.run_path(str(CARKIT), run_name='__main__')
        return
    if sys.argv[1:2] == ['--sounds']:
        from .sounds import main as make
        make(sys.argv[2])
        return
    ap = argparse.ArgumentParser(prog='car-mod-maker', description='Make a GT3 Revisited and GT4 Revisited car mod from a 3D model, step by step.')
    ap.add_argument('--port', type=int, default=0, help='the port on this computer (default: any free one)')
    ap.add_argument('--no-window', action='store_true', help='only print the address')
    a = ap.parse_args()
    from .server import serve
    serve(a.port, not a.no_window)


if __name__ == '__main__':
    main()
