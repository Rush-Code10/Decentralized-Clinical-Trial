from __future__ import annotations

from functools import lru_cache

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory


@lru_cache(maxsize=1)
def _message_classes():
    file_proto = descriptor_pb2.FileDescriptorProto()
    file_proto.name = "clinical_trial_update.proto"
    file_proto.package = "clinical"

    model_param = file_proto.message_type.add()
    model_param.name = "ModelParam"
    field = model_param.field.add()
    field.name = "name"
    field.number = 1
    field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
    field.type = descriptor_pb2.FieldDescriptorProto.TYPE_STRING
    field = model_param.field.add()
    field.name = "values"
    field.number = 2
    field.label = descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
    field.type = descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT

    vector_entry = file_proto.message_type.add()
    vector_entry.name = "VectorClockEntry"
    field = vector_entry.field.add()
    field.name = "node_id"
    field.number = 1
    field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
    field.type = descriptor_pb2.FieldDescriptorProto.TYPE_STRING
    field = vector_entry.field.add()
    field.name = "counter"
    field.number = 2
    field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
    field.type = descriptor_pb2.FieldDescriptorProto.TYPE_INT32

    update = file_proto.message_type.add()
    update.name = "ModelUpdate"
    for number, name, field_type in [
        (1, "sender_id", descriptor_pb2.FieldDescriptorProto.TYPE_STRING),
        (2, "local_epoch", descriptor_pb2.FieldDescriptorProto.TYPE_INT32),
        (3, "consent_granted", descriptor_pb2.FieldDescriptorProto.TYPE_BOOL),
        (4, "loss", descriptor_pb2.FieldDescriptorProto.TYPE_FLOAT),
        (5, "sample_count", descriptor_pb2.FieldDescriptorProto.TYPE_INT32),
        (6, "checkpoint_hash", descriptor_pb2.FieldDescriptorProto.TYPE_STRING),
    ]:
        field = update.field.add()
        field.name = name
        field.number = number
        field.label = descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
        field.type = field_type
    field = update.field.add()
    field.name = "params"
    field.number = 7
    field.label = descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
    field.type = descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE
    field.type_name = ".clinical.ModelParam"
    field = update.field.add()
    field.name = "vector_clock"
    field.number = 8
    field.label = descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
    field.type = descriptor_pb2.FieldDescriptorProto.TYPE_MESSAGE
    field.type_name = ".clinical.VectorClockEntry"

    pool = descriptor_pool.DescriptorPool()
    pool.Add(file_proto)
    return (
        message_factory.GetMessageClass(pool.FindMessageTypeByName("clinical.ModelParam")),
        message_factory.GetMessageClass(pool.FindMessageTypeByName("clinical.VectorClockEntry")),
        message_factory.GetMessageClass(pool.FindMessageTypeByName("clinical.ModelUpdate")),
    )


def serialize_model_update(
    sender_id: str,
    local_epoch: int,
    consent_granted: bool,
    loss: float,
    sample_count: int,
    checkpoint_hash: str,
    params: dict[str, list[float]],
    vector_clock: dict[str, int],
) -> bytes:
    ModelParam, VectorClockEntry, ModelUpdate = _message_classes()
    message = ModelUpdate()
    message.sender_id = sender_id
    message.local_epoch = local_epoch
    message.consent_granted = consent_granted
    message.loss = loss
    message.sample_count = sample_count
    message.checkpoint_hash = checkpoint_hash
    for name, values in params.items():
        item = message.params.add()
        item.name = name
        item.values.extend(values)
    for node_id, counter in vector_clock.items():
        entry = message.vector_clock.add()
        entry.node_id = node_id
        entry.counter = counter
    return message.SerializeToString()


def deserialize_model_update(payload: bytes) -> dict:
    _, _, ModelUpdate = _message_classes()
    message = ModelUpdate()
    message.ParseFromString(payload)
    return {
        "sender_id": message.sender_id,
        "local_epoch": int(message.local_epoch),
        "consent_granted": bool(message.consent_granted),
        "loss": float(message.loss),
        "sample_count": int(message.sample_count),
        "checkpoint_hash": message.checkpoint_hash,
        "params": {item.name: list(item.values) for item in message.params},
        "vector_clock": {item.node_id: int(item.counter) for item in message.vector_clock},
    }
