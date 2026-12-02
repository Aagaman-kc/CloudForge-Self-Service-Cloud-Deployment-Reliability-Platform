module "compute" {
  source = "../../modules/compute"

  cluster_name     = "cloudforge"
  instance_type    = "t3.small"
  allowed_ssh_cidr = "0.0.0.0/0"

  # No key_name → no SSH. Set to "<your-keypair-name>" if you created one.
  key_name = "my-aws-key"
}