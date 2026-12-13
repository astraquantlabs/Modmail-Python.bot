"""Filter registry. Add a filter class here to make it available to the pipeline."""
from .attachments import AttachmentFilter
from .blacklist import BlacklistFilter
from .caps import CapsFilter
from .characters import CharacterFilter,NewlineFilter
from .emoji import EmojiFilter
from .image_mod import ImageModerationFilter
from .links import InviteFilter,LinkFilter,NsfwLinkFilter
from .mentions import MentionFilter
from .spam import SimilarFilter,SpamFilter
from .zalgo import ZalgoFilter
FILTERS={item.key:item for item in (
    SpamFilter(),CapsFilter(),InviteFilter(),NsfwLinkFilter(),LinkFilter(),MentionFilter(),
    EmojiFilter(),AttachmentFilter(),ZalgoFilter(),SimilarFilter(),CharacterFilter(),
    NewlineFilter(),BlacklistFilter(),ImageModerationFilter())}
FILTER_NAMES={key:item.name for key,item in FILTERS.items()}
FILTER_DESCRIPTIONS={key:item.description for key,item in FILTERS.items()}
__all__=["FILTERS","FILTER_NAMES","FILTER_DESCRIPTIONS"]
