"""Remember how a search is going, because a bad driver can freeze the whole computer."""
import json
import os

RUNNING = "running"
WORDS = {True: "works ", False: "FAILS ", None: "SKIP  "}


class Progress:
    """The result of each version so far, in a file."""

    def __init__(self, path, question, resume):
        """question is everything that can change a result, such as the command."""
        self.path = path
        self.question = question
        self.results = self._read() if resume else {}

    def _read(self):
        if not self.path.exists():
            raise SystemExit("There is no search to resume.")
        saved = json.loads(self.path.read_text())
        if saved["question"] != self.question:
            raise SystemExit("The last search had other options, so it can't be resumed.")
        return saved["results"]

    def _save(self):
        with self.path.open("w") as file:
            json.dump({"question": self.question, "results": self.results}, file, indent=4)
            # Without this, a frozen computer can lose the last lines.
            file.flush()
            os.fsync(file.fileno())

    def _remember(self, name, result):
        self.results[name] = result
        self._save()
        return result

    def test(self, name, run):
        """Return the saved result of a version, or run it and save the result."""
        saved = self.results.get(name)
        if saved == RUNNING:
            print(f"FAILS  {name}: the computer or the search stopped during this version")
            return self._remember(name, False)
        if name in self.results:
            print(f"{WORDS[saved]} {name}: tested before")
            return saved
        self._remember(name, RUNNING)
        try:
            result = run()
        except KeyboardInterrupt:
            del self.results[name]
            self._save()  # stopped on purpose, so it says nothing about this version
            raise
        return self._remember(name, result)
