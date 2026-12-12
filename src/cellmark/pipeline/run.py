"""Execute the prepared notebooks headless, in parallel, keeping partial outputs on failure."""
import os
from concurrent.futures import ProcessPoolExecutor, as_completed

from ..notebook import read_nb, write_nb


def execute_one(path, kernel_name, timeout):
    from nbclient import NotebookClient
    nb = read_nb(path)
    client = NotebookClient(nb, kernel_name=kernel_name, timeout=timeout, allow_errors=True,
                            interrupt_on_timeout=True, resources={"metadata": {"path": os.path.dirname(path)}})
    err = None
    try:
        client.execute()
    except Exception as e:  # noqa: BLE001 -- dead kernel etc.: keep what ran
        err = f"{type(e).__name__}: {e}"
    meta = nb.metadata.setdefault("cellmark", {})
    meta["executed"] = True
    meta["run_error"] = err
    write_nb(nb, path)
    return err


def run(cfg, paths, only=None, force=False, log=print):
    todo = []
    for fn in sorted(os.listdir(paths.executed)):
        if not fn.endswith(".ipynb"):
            continue
        sid, path = fn[:-6], os.path.join(paths.executed, fn)
        if only and sid not in only:
            continue
        if not force and read_nb(path).metadata.get("cellmark", {}).get("executed"):
            continue
        todo.append((sid, path))
    log(f"  executing {len(todo)} notebook(s) with kernel {cfg['kernel']['name']!r}...")
    if not todo:
        return
    rc = cfg["run"]
    with ProcessPoolExecutor(max_workers=max(1, int(rc.get("parallel_kernels", 4)))) as ex:
        futs = {ex.submit(execute_one, p, cfg["kernel"]["name"], rc["cell_timeout"]): s for s, p in todo}
        for fut in as_completed(futs):
            sid = futs[fut]
            try:
                err = fut.result()
            except Exception as e:  # noqa: BLE001
                err = repr(e)
            log(f"  ran {sid}" + (f"  [run error: {err}]" if err else ""))
