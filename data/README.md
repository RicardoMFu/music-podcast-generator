# Local application data

The application creates raw crawler output, personal taste state, episode drafts, and cache files under this directory.

All generated contents are ignored in the public repository. This README is the only tracked file by default.

To share a small public fixture:

1. Put it under data/samples/.
2. Remove personal information and copyrighted long-form content.
3. Record its origin and rights in materials/manifest.csv.
4. Add a test that explains why the fixture is needed.

DATA_DIR may point the application to a private directory outside the checkout.

