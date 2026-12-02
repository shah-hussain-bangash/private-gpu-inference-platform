import unittest

from deploy.render import render


OPTIONS = {
    "namespace": "gpu-rehearsal",
    "client_namespace": "approved-client",
    "model_pvc": "approved-model",
    "secret": "inference-keys",
    "gateway_image": "registry.test/gateway@sha256:" + "a" * 64,
    "vllm_image": "vllm/vllm-openai@sha256:" + "b" * 64,
}


class DeploymentTests(unittest.TestCase):
    def test_service_only_exposes_gateway_and_selectors_match(self):
        deployment, service, network = render(**OPTIONS)["items"]
        self.assertEqual([obj["metadata"]["namespace"] for obj in (deployment, service, network)], [
            OPTIONS["namespace"],
        ] * 3)
        pod = deployment["spec"]["template"]
        labels = pod["metadata"]["labels"]
        self.assertEqual(deployment["spec"]["selector"]["matchLabels"], labels)
        self.assertEqual(service["spec"]["selector"], labels)
        self.assertEqual(network["spec"]["podSelector"]["matchLabels"], labels)
        self.assertEqual(service["spec"]["type"], "ClusterIP")
        self.assertEqual(service["spec"]["ports"], [{"name": "gateway", "port": 8000, "targetPort": "gateway"}])
        peer = network["spec"]["ingress"][0]["from"][0]
        self.assertEqual(peer["namespaceSelector"]["matchLabels"]["kubernetes.io/metadata.name"], "approved-client")
        self.assertEqual(peer["podSelector"]["matchLabels"], {"private-inference-client": "approved"})
        self.assertEqual(network["spec"]["egress"], [])

    def test_gpu_sidecar_uses_localhost_and_read_only_model(self):
        deployment = render(**OPTIONS)["items"][0]["spec"]
        pod_spec = deployment["template"]["spec"]
        gateway, vllm = pod_spec["containers"]
        self.assertEqual(deployment["strategy"], {"type": "Recreate"})
        self.assertEqual(deployment["replicas"], 1)
        self.assertEqual(vllm["resources"]["limits"]["nvidia.com/gpu"], 1)
        self.assertEqual(vllm["args"][vllm["args"].index("--host") + 1], "127.0.0.1")
        self.assertNotIn("ports", vllm)
        model = next(volume for volume in pod_spec["volumes"] if volume["name"] == "model")
        self.assertEqual(model["persistentVolumeClaim"], {"claimName": OPTIONS["model_pvc"], "readOnly": True})
        self.assertTrue(next(m for m in vllm["volumeMounts"] if m["name"] == "model")["readOnly"])
        self.assertEqual(gateway["readinessProbe"]["httpGet"]["path"], "/readyz")
        for container in (gateway, vllm):
            token_entries = [e for e in container["env"] if e["name"].endswith(("TOKEN", "API_KEY"))]
            self.assertTrue(token_entries)
            self.assertTrue(all(e["valueFrom"]["secretKeyRef"]["name"] == OPTIONS["secret"] for e in token_entries))

    def test_requires_immutable_images_and_usable_names(self):
        for key, invalid in (("vllm_image", "vllm/vllm-openai:latest"), ("namespace", 'bad"')):
            with self.subTest(key=key), self.assertRaises(ValueError):
                render(**{**OPTIONS, key: invalid})
