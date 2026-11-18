"""Pipeline modules in order. Each is runnable alone: python3 -m hs_pipeline.run <ep> --module <name>."""
from .topic_story import TopicStory
from .real_opening import RealOpening
from .trace import Trace2D
from .render import Render
from .qc import QC
from .hybrid import Hybrid
from .publish import Publish

ORDER = [TopicStory(), RealOpening(), Trace2D(), Render(), QC(), Publish()]
HYBRID_ORDER = [TopicStory(), RealOpening(), Hybrid(), Publish()]   # story mode "hybrid"
BY_NAME = {m.name: m for m in ORDER + [Hybrid()]}
