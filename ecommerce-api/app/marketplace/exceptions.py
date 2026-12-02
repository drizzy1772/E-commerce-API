

class MarketplaceError(Exception):
    def __init__(self, message: str = "Error in work of marketplace"):
        self.message = message
        super().__init__(message)

class PromptVersionNotFoundError(MarketplaceError):
    pass


class ListingInactiveError(MarketplaceError):
    
    pass


class SelfPurchaseNotAllowedError(MarketplaceError):
    pass


class ActiveOrderExistsError(MarketplaceError):
    pass


class OrderNotFoundError(MarketplaceError):
    pass


class InvalidOrderStatusError(MarketplaceError):
    pass
