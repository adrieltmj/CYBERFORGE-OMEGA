"""Read-only interoperability contract, not a platform certification."""
import platform
import sys
from omega_version import PRODUCT_VERSION
from omega_workbench import VERSION
from omega_operations import OPERATIONS
from omega_creation import SKILLS
from omega_projects import LIMIT,MAX_PAYLOAD
from omega_project_bundle import MAX_NODES,MAX_BUNDLE_BYTES

def integration_contract(tune,budget):
    return dict(schema=1,workbench_version=PRODUCT_VERSION, report_format_version=VERSION,operation_count=len(OPERATIONS),
                skill_count=len(SKILLS),python_version=platform.python_version(),
                platform=platform.system(),architecture=platform.machine(),
                runtime_platform=sys.platform,profile=tune['profile'],
                effective_cpus=tune['hardware'].get('effective_cpus'),
                worker_limit=tune['limits']['workers'],plan_credit_limit=budget,
                formats=dict(recipe=1,project_bundle=1,csv_preview=1),
                limits=dict(project_nodes=LIMIT,project_payload_bytes=MAX_PAYLOAD,
                            bundle_nodes=MAX_NODES,bundle_bytes=MAX_BUNDLE_BYTES),
                transport='local_same_origin_http_json',
                pages=['/','/workbench','/atelier'],
                native_runtime_verified=False,external_code_loading=False)
