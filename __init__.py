try:
    from .kling_nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS
except ImportError:
    # Standalone (pytest / direct script) import path.
    from kling_nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

try:
    from .kling3_full import (
        NODE_CLASS_MAPPINGS as KLING3_FULL_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING3_FULL_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling3_full import (
        NODE_CLASS_MAPPINGS as KLING3_FULL_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING3_FULL_NODE_DISPLAY_NAME_MAPPINGS,
    )

NODE_CLASS_MAPPINGS.update(KLING3_FULL_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING3_FULL_NODE_DISPLAY_NAME_MAPPINGS)

try:
    from .kling4_cli import (
        NODE_CLASS_MAPPINGS as KLING4_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING4_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling4_cli import (
        NODE_CLASS_MAPPINGS as KLING4_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING4_NODE_DISPLAY_NAME_MAPPINGS,
    )

NODE_CLASS_MAPPINGS.update(KLING4_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING4_NODE_DISPLAY_NAME_MAPPINGS)

try:
    from .kling_image_modern import (
        NODE_CLASS_MAPPINGS as KLING_IMAGE_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_IMAGE_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling_image_modern import (
        NODE_CLASS_MAPPINGS as KLING_IMAGE_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_IMAGE_NODE_DISPLAY_NAME_MAPPINGS,
    )

NODE_CLASS_MAPPINGS.update(KLING_IMAGE_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING_IMAGE_NODE_DISPLAY_NAME_MAPPINGS)

try:
    from .kling_video_dynamic import (
        NODE_CLASS_MAPPINGS as KLING_VIDEO_DYNAMIC_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_VIDEO_DYNAMIC_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling_video_dynamic import (
        NODE_CLASS_MAPPINGS as KLING_VIDEO_DYNAMIC_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_VIDEO_DYNAMIC_NODE_DISPLAY_NAME_MAPPINGS,
    )

NODE_CLASS_MAPPINGS.update(KLING_VIDEO_DYNAMIC_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING_VIDEO_DYNAMIC_NODE_DISPLAY_NAME_MAPPINGS)

try:
    from .kling4_rest import (
        NODE_CLASS_MAPPINGS as KLING4_REST_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING4_REST_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling4_rest import (
        NODE_CLASS_MAPPINGS as KLING4_REST_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING4_REST_NODE_DISPLAY_NAME_MAPPINGS,
    )

NODE_CLASS_MAPPINGS.update(KLING4_REST_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING4_REST_NODE_DISPLAY_NAME_MAPPINGS)


# Experimental image 4.0 REST nodes are isolated from production image nodes.
try:
    from .kling_image4_preview import (
        NODE_CLASS_MAPPINGS as KLING_IMAGE4_PREVIEW_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_IMAGE4_PREVIEW_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling_image4_preview import (
        NODE_CLASS_MAPPINGS as KLING_IMAGE4_PREVIEW_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_IMAGE4_PREVIEW_NODE_DISPLAY_NAME_MAPPINGS,
    )
NODE_CLASS_MAPPINGS.update(KLING_IMAGE4_PREVIEW_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING_IMAGE4_PREVIEW_NODE_DISPLAY_NAME_MAPPINGS)


# Local CPU layer tools are available without rembg installed; only the
# Remove Background node imports rembg on execution.
try:
    from .kling_cpu_layers import (
        NODE_CLASS_MAPPINGS as KLING_CPU_LAYER_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_CPU_LAYER_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling_cpu_layers import (
        NODE_CLASS_MAPPINGS as KLING_CPU_LAYER_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_CPU_LAYER_NODE_DISPLAY_NAME_MAPPINGS,
    )
NODE_CLASS_MAPPINGS.update(KLING_CPU_LAYER_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING_CPU_LAYER_NODE_DISPLAY_NAME_MAPPINGS)


# Kling custom voice management and official stock voice library.
try:
    from .kling_voice_nodes import (
        NODE_CLASS_MAPPINGS as KLING_VOICE_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_VOICE_NODE_DISPLAY_NAME_MAPPINGS,
    )
except ImportError:
    from kling_voice_nodes import (
        NODE_CLASS_MAPPINGS as KLING_VOICE_NODE_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as KLING_VOICE_NODE_DISPLAY_NAME_MAPPINGS,
    )
NODE_CLASS_MAPPINGS.update(KLING_VOICE_NODE_CLASS_MAPPINGS)
NODE_DISPLAY_NAME_MAPPINGS.update(KLING_VOICE_NODE_DISPLAY_NAME_MAPPINGS)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

# Optional ComfyUI UI enhancements (live dropdown after first voice-library run).
WEB_DIRECTORY = "./web"

# Read-only server route: populate the Voice Library as soon as the workflow opens.
# register_routes() gracefully skips standalone pytest imports without PromptServer.
try:
    from .kling_voice_catalog_api import register_routes as _register_voice_catalog_routes
except ImportError:
    from kling_voice_catalog_api import register_routes as _register_voice_catalog_routes
_register_voice_catalog_routes()
