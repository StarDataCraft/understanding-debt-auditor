<!-- understanding-debt-auditor -->
### Before you merge: which of these would your tests miss?

Each edit below changes one line that this pull request adds. UDA made each one in a separate copy and ran the 178 tests that pass today. Decide before you open the answer. Any number can be right, including none.

**A.** `tenacity/wait.py:50`

```diff
- if other == 0:
+ if not (other == 0):
```

**B.** `tenacity/__init__.py:422`

```diff
- if not self.wait:  # type: ignore[truthy-bool]
+ if not (not self.wait):  # type: ignore[truthy-bool]
```

**C.** `tenacity/__init__.py:423`

```diff
- retry_state.upcoming_sleep = 0.0
+ retry_state.upcoming_sleep = 1.0
```

**D.** `tenacity/wait.py:45`

```diff
- if isinstance(other, int):
+ if not (isinstance(other, int)):
```

<details>
<summary>Show the answer</summary>

- **A.** **Caught** by 2 tests, such as `TestWaitConditions::test_wait_arbitrary_sum`.
- **B.** **Caught.** The test suite timed out.
- **C.** **Missed.** The tests run this line and saw no difference. Either a test is missing, or the two versions really do behave the same. Which is it?
- **D.** **Caught** by 3 tests, such as `TestWaitConditions::test_wait_arbitrary_sum`.

For a missed edit, you are the only check. If you can say what would go wrong, you understand the line. A test that fails on the edit would keep that knowledge in the project.

</details>

UDA also found 2 changed functions it could not read. Please check these yourself:

- `tenacity/wait.py:98 wait_combine.__init__`
- `tenacity/wait.py:102 wait_combine.__call__`

<sub>This does not block merging and records nothing about you.</sub>
