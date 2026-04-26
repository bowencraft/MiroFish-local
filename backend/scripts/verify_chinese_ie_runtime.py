from app.config import Config
from app.services.chinese_ie.runtime import build_candidate_extractor


def main():
    settings = Config.get_graph_stack_settings()
    extractor = build_candidate_extractor(
        ie_mode=settings.ie_mode,
        uie_model=settings.uie_model,
        uie_task_path=settings.uie_task_path,
    )
    print(type(extractor).__name__)


if __name__ == "__main__":
    main()
