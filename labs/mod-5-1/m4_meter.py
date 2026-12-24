"""A meter for DuckDB: it counts the bytes that a query really reads from files. Paths that start with meter:// go through it."""
import threading

from fsspec.implementations.local import LocalFileSystem


class MeteredFile:
    """One open file. Every reading thread gets its own handle, so that parallel reads do not disturb each other."""

    def __init__(self, path, meter):
        self.path, self.meter, self.handles, self.closed = path, meter, {}, False

    def handle(self):
        me = threading.get_ident()
        if me not in self.handles:
            self.handles[me] = open(self.path, "rb")
        return self.handles[me]

    def seek(self, position, whence=0):
        return self.handle().seek(position, whence)

    def tell(self):
        return self.handle().tell()

    def read(self, size=-1):
        data = self.handle().read(size)
        with self.meter.lock:
            self.meter.bytes += len(data)
        return data

    def close(self):
        for f in self.handles.values():
            f.close()
        self.closed = True

    def flush(self):
        pass

    def readable(self):
        return True

    def seekable(self):
        return True

    def writable(self):
        return False


class Meter(LocalFileSystem):
    protocol = "meter"
    cachable = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bytes, self.lock = 0, threading.Lock()

    def _open(self, path, mode="rb", **kwargs):
        return MeteredFile(self._strip_protocol(path), self)


def measured(sql):
    """Run SQL in a new DuckDB. Returns (rows, bytes read through meter:// paths)."""
    import duckdb
    con, meter = duckdb.connect(), Meter()
    con.register_filesystem(meter)
    try:
        cur = con.execute(sql)
        rows = cur.fetchall() if cur is not None and cur.description else []
        return rows, meter.bytes
    finally:
        con.close()
