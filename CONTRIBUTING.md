# Contributing

Bug reports, fixes and evaluation improvements are welcome.

1. Fork the repository and create a branch.
2. `pip install -r requirements-dev.txt`
3. Make the change and add or update tests in `tests/`.
4. Run `python -m pytest` and make sure it passes.
5. If you change the model, preprocessing or class order, re-run `scripts/evaluate_model.py` and update the numbers in the README. Never report validation accuracy as test accuracy.
6. Open a pull request describing what changed and why.

Please do not commit datasets, credentials, `.env` files or uploaded images.

By submitting a contribution you confirm that you have the right to submit it and agree that it is distributed under the repository's MIT licence (`LICENSE`). Do not contribute third-party datasets, images or model weights without a clear licence that allows redistribution.
