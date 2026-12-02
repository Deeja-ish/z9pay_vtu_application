from decimal import Decimal
from celery import shared_task
from z9pay_integration.client import Z9PayClient
from .models import Network, DataPlan
import re



def _extra_validity(plan_name: str) -> str:
    match = re.search(r"\(([^)]+)\)", plan_name)
    if match:
        return match.group(1).strip()
    if "7 Days":
        return "7 Days"
    if "24 Days":
        return "24 Days"
    if "30 Days":
        return "30 Days"

def _normalize_network_name(name: str) -> str:
    upper_name = name.upper().strip()
    if upper_name.startswith("AIRTEL"):
        return "AIRTEL"
    if upper_name.startswith("GLO"):
        return "GLO"
    if upper_name.startswith("9MOBILE") or upper_name.startswith("ETISALAT"):
        return "9MOBILE"
    if upper_name.startswith("MTN"):
        return "MTN"
    return upper_name
    



@shared_task
def sync_catalog_from_z9pay(default_markup_naira: str = "20.00"):
    """
    Fetches networks from GET /data/networks/ and plans from GET /data/networks/{id}/plans/
    and updates our local database cost prices.
    """
    markup = Decimal(default_markup_naira)
    networks = Z9PayClient.get_data_networks()

    for net_data in networks:
        z9pay_id = str(net_data.get("id"))
        net_name = net_data.get("name", "").strip()
        service_id = str(net_data.get("service_id", ""))
        normalized_code = _normalize_network_name(net_name)

        network_obj, _ = Network.objects.update_or_create(
            z9pay_network_id=z9pay_id,
            defaults={"name": net_name, "code": normalized_code, "z9pay_service_id": service_id},
        )

        # Now fetch GET /data/networks/{id}/plans/ for this network
        plans = Z9PayClient.get_network_data_plans(z9pay_id)
        for plan_data in plans:
            variation_id = str(plan_data['variation_id'])
            plan_name = plan_data.get("name", "Data Plan").strip()
            raw_cost = plan_data.get("api_seller_price") or plan_data.get("normal_price") or 0
            cost_price = Decimal(str(raw_cost))
            plan_type = str(plan_data.get("plan_type", "general")).lower()
            validity = _extra_validity(plan_name)

            existing_plan = DataPlan.objects.filter(z9pay_plan_code=variation_id).first()
            if existing_plan:
                # Update cost_price if Z9Pay changed their price; ensure selling_price stays profitable
                existing_plan.network = network_obj
                existing_plan.z9pay_plan_id = plan_data.get("id")
                existing_plan.cost_price = cost_price
                existing_plan.category = plan_type
                existing_plan.validity = validity
                if existing_plan.selling_price <= cost_price:
                    existing_plan.selling_price = cost_price + markup
                existing_plan.save(
                    update_fields=["network", "z9pay_plan_id", "cost_price", "category", "validity", "selling_price", "updated_at"]
                )
            else:
                DataPlan.objects.create(
                    network=network_obj,
                    name=plan_name,
                    category=plan_type,
                    validity=validity,
                    z9pay_plan_id=plan_data.get("id"),
                    z9pay_plan_code=variation_id,
                    cost_price=cost_price,
                    selling_price=cost_price + markup,
                )