"""Parse RAM and storage minima independently from price and retrieval."""
import re

PAIR = re.compile(r"(?<![\w.,])(3|4|6|8|12|16|18|24|32|36|48|64|96|128)\s*(?:gb|гб)?\s*[/+]\s*(?:(32|64|128|256|512|1024|2048|4096)\s*(?:gb|гб)?|([1248])\s*(?:tb|тб))(?!\w)", re.IGNORECASE)
RAM = re.compile(r"(?<![\w.,])(?:(\d{1,3})\s*(?:gb|гб)\s*(?:ram|operativ|озу)|(?:ram|operativ|озу)\s*(\d{1,3})\s*(?:gb|гб))(?!\w)", re.IGNORECASE)
STORAGE = re.compile(r"(?<![\w.,])(?:ssd\s*|hdd\s*)?(\d{1,4})\s*(gb|tb|гб|тб)(?:\s*(?:ssd|hdd|xotira))?(?!\w)", re.IGNORECASE)


def memory_limits(query):
    ram, storage = [], []

    def pair(m):
        ram.append(int(m[1]))
        storage.append(int(m[2]) if m[2] else int(m[3]) * 1024)
        return " "

    def memory(m):
        ram.append(int(m[1] or m[2]))
        return " "

    def disk(m):
        storage.append(int(m[1]) * (1024 if m[2].lower() in ("tb", "тб") else 1))
        return " "

    clean = PAIR.sub(pair, query)
    clean = RAM.sub(memory, clean)
    clean = STORAGE.sub(disk, clean)
    return " ".join(clean.split()), max(ram, default=None), max(storage, default=None)

def title_memory(title):
    """Conservative title evidence for hard constraints; unknown is not a match."""
    rams, disks = [], []
    def pair(m):
        rams.append(int(m[1]))
        disks.append(int(m[2]) if m[2] else int(m[3])*1024)
        return " "
    def memory(m):
        rams.append(int(m[1] or m[2]))
        return " "
    rest = RAM.sub(memory, PAIR.sub(pair, title))
    # Bare small capacities and explicit GPU memory are not disk evidence.
    for m in STORAGE.finditer(rest):
        value = int(m[1]) * (1024 if m[2].lower() in ("tb", "тб") else 1)
        phrase = m[0].lower()
        after = rest[m.end():]
        if (re.match(r"\s*(?:vram|gddr\d*|видеопамять)\b", after, re.I)
                or re.search(r"\b(?:vram|gddr\d*|видеопамять)\s*$", rest[:m.start()], re.I)):
            continue
        if value >= 128 or re.search(r"ssd|hdd|xotira", phrase):
            disks.append(value)
    return max(rams, default=None), max(disks, default=None)
