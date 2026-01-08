"""
Serializers for finance API
"""
from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from .models import (
    Account, Category, Merchant, Tag, Transaction, Transfer,
    Budget, Goal, ImportBatch, CategorizationRule, NotificationSetting
)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password_confirm', 'first_name', 'last_name']

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password": "Пароли не совпадают"})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(**validated_data)
        return user


class AccountSerializer(serializers.ModelSerializer):
    current_balance = serializers.ReadOnlyField()

    class Meta:
        model = Account
        fields = ['id', 'name', 'currency', 'type', 'initial_balance', 'is_archived', 'current_balance', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class CategorySerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'kind', 'parent', 'icon', 'color', 'is_system', 'children', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_children(self, obj):
        if hasattr(obj, 'children'):
            return CategorySerializer(obj.children.all(), many=True).data
        return []


class MerchantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Merchant
        fields = ['id', 'name', 'aliases', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['id', 'name', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class TransactionSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    merchant_name = serializers.CharField(source='merchant.name', read_only=True, allow_null=True)
    tag_names = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        fields = [
            'id', 'account', 'account_name', 'amount', 'currency', 'type', 'occurred_at',
            'description', 'merchant', 'merchant_name', 'category', 'category_name',
            'status', 'external_id', 'import_hash', 'metadata', 'tags', 'tag_names',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'import_hash', 'created_at', 'updated_at']

    def get_tag_names(self, obj):
        return [tag.name for tag in obj.tags.all()]


class TransferSerializer(serializers.ModelSerializer):
    from_account_name = serializers.CharField(source='from_account.name', read_only=True)
    to_account_name = serializers.CharField(source='to_account.name', read_only=True)

    class Meta:
        model = Transfer
        fields = [
            'id', 'from_account', 'from_account_name', 'to_account', 'to_account_name',
            'amount_from', 'amount_to', 'occurred_at', 'fee', 'description',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def create(self, validated_data):
        transfer = Transfer.objects.create(**validated_data)
        transfer.create_transactions()
        return transfer


class BudgetSerializer(serializers.ModelSerializer):
    spent_amount = serializers.ReadOnlyField()
    remaining_amount = serializers.ReadOnlyField()
    is_exceeded = serializers.ReadOnlyField()
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)

    class Meta:
        model = Budget
        fields = [
            'id', 'period', 'period_start', 'category', 'category_name',
            'limit_amount', 'rollover', 'spent_amount', 'remaining_amount',
            'is_exceeded', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class GoalSerializer(serializers.ModelSerializer):
    status = serializers.ReadOnlyField()
    progress_percent = serializers.SerializerMethodField()
    linked_account_name = serializers.CharField(source='linked_account.name', read_only=True, allow_null=True)

    class Meta:
        model = Goal
        fields = [
            'id', 'name', 'target_amount', 'current_progress', 'target_date',
            'linked_account', 'linked_account_name', 'tag', 'status', 'progress_percent',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'status', 'created_at', 'updated_at']

    def get_progress_percent(self, obj):
        if obj.target_amount > 0:
            return float((obj.current_progress / obj.target_amount) * 100)
        return 0


class ImportBatchSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.name', read_only=True)

    class Meta:
        model = ImportBatch
        fields = [
            'id', 'account', 'account_name', 'source', 'filename',
            'started_at', 'finished_at', 'status', 'stats', 'errors',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'started_at', 'finished_at', 'status', 'stats', 'errors', 'created_at', 'updated_at']


class CategorizationRuleSerializer(serializers.ModelSerializer):
    set_category_name = serializers.CharField(source='set_category.name', read_only=True, allow_null=True)
    set_merchant_name = serializers.CharField(source='set_merchant.name', read_only=True, allow_null=True)
    set_tag_names = serializers.SerializerMethodField()

    class Meta:
        model = CategorizationRule
        fields = [
            'id', 'priority', 'condition', 'pattern', 'set_category', 'set_category_name',
            'set_merchant', 'set_merchant_name', 'set_tags', 'set_tag_names', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_set_tag_names(self, obj):
        return [tag.name for tag in obj.set_tags.all()]


class NotificationSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationSetting
        fields = [
            'id', 'channel', 'enabled', 'frequency', 'budget_threshold_percent',
            'large_transaction_threshold', 'duplicate_detection_enabled',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

