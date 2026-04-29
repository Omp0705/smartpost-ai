from .service import get_time_slot_prediction_service


def print_recommendation(
    title: str,
    rankings: list[dict[str, float]],
    customer_id: str,
    area: str,
    address_type: str,
) -> None:
    print(f"\n{title}")
    print(f"Customer: {customer_id} | Area: {area} | Address Type: {address_type}")
    for index, result in enumerate(rankings, start=1):
        print(f"{index}. {result['slot']} -> {result['probability']:.2%}")

    top_choice = rankings[0]
    fallback = rankings[1]
    print(f"Recommended Slot: {top_choice['slot']}")
    print(f"Fallback Slot: {fallback['slot']}")


def main() -> None:
    service = get_time_slot_prediction_service()

    known_customer = [
        {"slot": item.slot, "probability": item.probability}
        for item in service.predict_slots(
            customer_id="CUST0416",
            area="Nehru Place",
            pin_code_cluster="110019",
            address_type="OFFICE",
            initial_sender_slot="10_12",
            booking_date="2026-03-10",
            delivery_date="2026-03-12",
            previous_failed_attempts=0,
        )
    ]
    print_recommendation(
        title="Known Customer Example",
        rankings=known_customer,
        customer_id="CUST0416",
        area="Nehru Place",
        address_type="OFFICE",
    )

    cold_start = [
        {"slot": item.slot, "probability": item.probability}
        for item in service.predict_slots(
            customer_id="NEWCUST9001",
            area="Powai",
            pin_code_cluster="400076",
            address_type="HOME",
            initial_sender_slot="12_02",
            booking_date="2026-03-10",
            delivery_date="2026-03-13",
            previous_failed_attempts=0,
        )
    ]
    print_recommendation(
        title="Cold Start Example",
        rankings=cold_start,
        customer_id="NEWCUST9001",
        area="Powai",
        address_type="HOME",
    )


if __name__ == "__main__":
    main()
