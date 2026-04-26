from app.services.graphiti_runtime.native_contract import GraphitiNativeContract
from app.services.graphiti_runtime.runtime import GraphitiRuntimeSettings


def test_graphiti_native_contract_reports_build_search_capabilities():
    settings = GraphitiRuntimeSettings(
        uri="bolt://127.0.0.1:17687",
        database="neo4j",
        llm_model="openai:gpt-4o-mini",
        execution_mode="isolated",
        python_bin="/tmp/python",
        helper_script="/tmp/helper.py",
        state_file="/tmp/graphiti-state.json",
    )

    contract = GraphitiNativeContract.from_settings(settings)

    assert contract.supports_build is True
    assert contract.supports_search is True
    assert contract.mode == "isolated"
    assert contract.supports_shared_state is True
