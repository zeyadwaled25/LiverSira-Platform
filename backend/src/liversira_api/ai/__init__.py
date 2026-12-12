"""The AI integration boundary (audit Slice 1).

``adapter`` is the only module of the API that imports ``liversira_ai``, the frozen LiverSira-AI
package from the ``ml/`` submodule. ``contracts`` holds the Platform-owned, versioned shapes of an
inference record; ``registry`` turns the AI package's own frozen files into model metadata.
"""
