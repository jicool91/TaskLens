import unittest

from services.ai import AIService


class DummyUsage:
    prompt_token_count = 100
    total_token_count = 250


class AIServiceTests(unittest.TestCase):
    def test_compute_usage(self):
        service = AIService(api_key="invalid", model_name="models/gemini-2.5-flash", input_price_per_mil=0.3, output_price_per_mil=2.5)
        prompt, completion, cost = service.compute_usage(DummyUsage())
        self.assertEqual(prompt, 100)
        self.assertEqual(completion, 150)
        self.assertAlmostEqual(cost, (100/1_000_000*0.3) + (150/1_000_000*2.5))


if __name__ == "__main__":
    unittest.main()
