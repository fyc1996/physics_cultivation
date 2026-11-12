import unittest

from prototype.shared_world.tools.regional_supply_diagnostic import compare


class RegionalSupplyDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = compare(seed=61)

    def test_charter_blocks_the_trip_and_the_fields_supply(self):
        branches = self.report['branches']
        control, restricted = branches['open'], branches['restricted']
        self.assertTrue(control['outbound']['accepted'])
        self.assertFalse(restricted['outbound']['accepted'])
        self.assertEqual('local_pass_required', restricted['outbound']['reason'])
        self.assertEqual('source_not_local', restricted['gather']['reason'])
        self.assertIsNone(restricted['harvest'])
        self.assertIsNone(restricted['trade'])
        self.assertEqual([0, 0, 0, 0], [row['valley_rice'] for row in restricted['timeline']])
        self.assertEqual([0, 300, 600, 900], [row['elapsed'] for row in control['timeline']])
        self.assertEqual(['valley', 'fields', 'fields', 'valley'],
                         [row['carrier_location'] for row in control['timeline']])
        self.assertEqual([0, 0, 0, 4], [row['valley_rice'] for row in control['timeline']])
        self.assertEqual([20, 20, 16, 16], [row['source_stock'] for row in control['timeline']])
        self.assertEqual([20, 20, 20, 20], [row['source_stock'] for row in restricted['timeline']])

    def test_backed_pass_restores_transport_and_actual_trade(self):
        branches = self.report['branches']
        permitted = branches['permitted']
        self.assertTrue(permitted['permit']['accepted'])
        self.assertEqual(2, permitted['collateral_allocated_grams'])
        for name in ('open', 'permitted'):
            with self.subTest(name=name):
                branch = branches[name]
                self.assertEqual(branch['gather']['reference'], branch['harvest']['origin'])
                self.assertEqual(4, branch['harvest']['quantity'])
                self.assertEqual(600, branch['harvest']['elapsed'])
                self.assertEqual(4, branch['trade']['buyer_batch_quantity'])
                self.assertEqual(-3, branch['trade']['buyer_money_delta'])
                self.assertEqual(3, branch['trade']['carrier_money_delta'])
                self.assertEqual(900, branch['trade']['elapsed'])

    def test_remote_witness_learns_only_upon_returning_to_a_board(self):
        branches = self.report['branches']
        for name in ('restricted', 'permitted'):
            with self.subTest(name=name):
                branch = branches[name]
                self.assertEqual([], branch['remote_charters'])
                self.assertEqual([branch['charter']], branch['returned_charters'])
                self.assertGreater(branch['notice']['sequence'], branch['harvest']['sequence']
                                   if branch['harvest'] else branch['charter_sequence'])
                self.assertEqual(1200, branch['notice']['elapsed'])
        self.assertEqual([], branches['open']['returned_charters'])
        self.assertIsNone(branches['open']['notice'])

    def test_same_snapshot_and_seed_reproduce_the_report(self):
        self.assertEqual(self.report, compare(seed=61))
